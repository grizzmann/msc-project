#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <map>
#include <memory>
#include <numeric>

#include "simu5g/stack/phy/channelmodel/NtnChannelModel.h"
#include "simu5g/common/binder/Binder.h"
#include "simu5g/stack/phy/PhyUe.h"

namespace ntncaslicing {
using namespace omnetpp;
using namespace simu5g;

namespace {
struct AuditFile {
    std::ofstream stream;
    explicit AuditFile(const std::string& path) {
        const auto parent = std::filesystem::path(path).parent_path();
        if (!parent.empty())
            std::filesystem::create_directories(parent);
        stream.open(path);
        if (!stream)
            throw cRuntimeError("Cannot create SINR audit file %s", path.c_str());
        stream.exceptions(std::ios::badbit | std::ios::failbit);
        stream << "time_s,event,ue,cell,serving_cell,carrier_hz,domain,covered,finite,valid,"
                  "attenuation_db,sentinel,tx_power_dbm,rsrp_band_mean_dbm,"
                  "denominator_band_mean_dbm,sinr_band_mean_db,noise_dbm,"
                  "ue_x_m,ue_y_m,ue_z_m,bs_x_m,bs_y_m,bs_z_m\n";
        stream << std::setprecision(17);
    }
};

// All models of a run share a writer. Weak ownership closes it with the last
// model and permits repeated simulations in one process without stale output.
std::shared_ptr<AuditFile> auditFile(cSimulation *simulation, const std::string& path) {
    using Key = std::pair<cSimulation *, std::string>;
    static std::map<Key, std::weak_ptr<AuditFile>> files;
    auto& entry = files[{simulation, path}];
    auto writer = entry.lock();
    if (!writer) {
        writer = std::make_shared<AuditFile>(path);
        entry = writer;
    }
    return writer;
}
double mean(const std::vector<double>& values) {
    return values.empty() ? std::numeric_limits<double>::quiet_NaN()
        : std::accumulate(values.begin(), values.end(), 0.0) / values.size();
}
}

class NtnSinrObserver : public NtnChannelModel {
    bool capturingDesiredAttenuation_ = false;
    double desiredAttenuation_ = std::numeric_limits<double>::quiet_NaN();
    std::shared_ptr<AuditFile> writer_;

  public:
    using NtnChannelModel::getRSRP;
    using NtnChannelModel::getSINR;

    double getAttenuation(const RadioLink& link) override {
        const double value = NtnChannelModel::getAttenuation(link);
        if (capturingDesiredAttenuation_)
            desiredAttenuation_ = value;
        return value;
    }

    std::vector<double> getRSRP(const RadioLink& link, double txPower) override {
        desiredAttenuation_ = std::numeric_limits<double>::quiet_NaN();
        capturingDesiredAttenuation_ = true;
        auto result = StochasticChannelModel::getRSRP(link, txPower);
        capturingDesiredAttenuation_ = false;
        return result;
    }

    std::vector<double> getSINR(const RadioLink& link, UserControlInfo *info,
            std::vector<double> rsrp) override {
        // Save the desired budget before the base method evaluates interferers.
        const double attenuation = desiredAttenuation_;
        const double received = mean(rsrp);
        auto result = StochasticChannelModel::getSINR(link, info, std::move(rsrp));
        if (!collectSinrStatistics_ || link.dir != DL || info->getFrameType() != FEEDBACKPKT)
            return result;

        const double sinr = mean(result);
        const bool covered = isLinkCovered(link);
        const bool finite = std::isfinite(attenuation) && std::isfinite(received) && std::isfinite(sinr)
            && std::isfinite(thermalNoise_ + link.noiseFigure)
            && !result.empty()
            && std::all_of(result.begin(), result.end(), [](double x) { return std::isfinite(x); });
        const bool valid = covered && finite;
        const MacNodeId uid = link.rxId;
        auto *uePhy = check_and_cast<PhyUe *>(binder_->getPhyByNodeId(uid));
        auto *ueModel = uePhy->getChannelModel(info->getCarrierFrequency());
        if (valid) {
            static const simsignal_t signal = registerSignal("validMeasuredSinrDl");
            ueModel->emit(signal, sinr);
        }

        const auto path = par("sinrAuditFile").stdstringValue();
        if (!path.empty()) {
            if (!writer_)
                writer_ = auditFile(getSimulation(), path);
            auto& out = writer_->stream;
            const auto *ue = binder_->getNodeModule(uid);
            const auto& a = link.rxCoord;
            const auto& b = link.txCoord;
            out << simTime().dbl() << ',' << getSimulation()->getEventNumber() << ','
                << ue->getFullName() << ',' << num(link.cellId) << ','
                << num(binder_->getServingNode(uid)) << ',' << carrierFrequencyHz_ << ','
                << (isNtnLink(link) ? "NTN" : "TN") << ',' << covered << ',' << finite << ',' << valid << ','
                << attenuation << ',' << (attenuation == ATT_OUT_OF_COVERAGE) << ','
                << info->getTxPower() << ',' << received << ',' << received - sinr << ',' << sinr << ','
                << thermalNoise_ + link.noiseFigure << ','
                << a.x << ',' << a.y << ',' << a.z << ',' << b.x << ',' << b.y << ',' << b.z << '\n';
        }
        return result;
    }
};
Define_Module(NtnSinrObserver);
}

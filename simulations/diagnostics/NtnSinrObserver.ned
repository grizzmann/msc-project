package ntncaslicing.simulations.diagnostics;

import simu5g.stack.phy.channelmodel.NtnChannelModel;

// Passive, study-owned instrumentation. The inherited raw SINR, feedback,
// interference, reception decisions and RNG calls are retained.
simple NtnSinrObserver extends NtnChannelModel
{
    parameters:
        @class(ntncaslicing::NtnSinrObserver);
        string sinrAuditFile = default(""); // One shared CSV per simulation run
        @signal[validMeasuredSinrDl](type=double);
        @statistic[validMeasuredSinrDl](title="Band-mean feedback SINR on a covered finite DL link"; unit="dB"; record=count,mean,vector);
}

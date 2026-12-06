//
// Enabling Service Isolation in Integrated Terrestrial-Satellite Networks:
// a Carrier Aggregation Approach -- simulation model
//

package ntncaslicing.simulations;

import inet.networklayer.configurator.contract.IL3NetworkConfigurator;
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.networklayer.ipv4.RoutingTableRecorder;
import inet.node.ethernet.Eth10G;
import inet.node.inet.Router;
import inet.node.inet.StandardHost;
import inet.visualizer.canvas.integrated.IntegratedCanvasVisualizer;
import simu5g.common.binder.Binder;
import simu5g.common.carrierAggregation.CarrierAggregation;
import simu5g.corenetwork.bearerConfigurator.BearerConfigurator;
import simu5g.corenetwork.coreControl.CoreControl;
import simu5g.nodes.BackgroundCell;
import simu5g.nodes.NrUe;
import simu5g.nodes.Upf;
import simu5g.nodes.gNodeB;
import simu5g.world.radio.LteChannelControl;

//
// Integrated terrestrial / non-terrestrial (IT-NTN) access network of the paper:
// two terrestrial gNodeBs whose coverage overlaps, 31 LEO satellite gNodeBs
// (LEO1..LEO9 and LEO[0..21]) passing beside them, and
// two UE populations served by a 5G core:
//
//   ueEmbb[0..numEmbbUes-1]  eMBB slice UEs
//   ueMmtc[0..numMmtcUes-1]  mMTC slice UEs
//
// Terrestrial cells (TN), 4 km apart along y = 1 km. No cell has a coverage
// limit: which cell serves a UE follows from the signals it measures. The
// satellites fly along x = 75 km, 24.4 km from TN2 (positions in omnetpp.ini),
// each with one 50 km beam pointing at the ground below it (TR 38.811 section
// 6.4.1 antenna pattern): its gain is 3 dB down 23.1 km from the track and
// falls gradually beyond, so the satellites reach and interfere as far as
// their beams do:
//
//   TN1  cell 22  x = 46.6 km   28.4 km from the track (beam -4.7 dB)
//   TN2  cell 1   x = 50.6 km   24.4 km from the track (beam -3.4 dB)
//
// The data network (serverOne for eMBB traffic and serverMmtc for mMTC traffic,
// behind routerOne) reaches the anchor UPF (upf),
// which serves every gNodeB through an intermediate UPF of its own: iUpf1..iUpf9
// and iUpfLEO[0..21] for satellites; iUpfTN1 and iUpfTN2 for TN1 and TN2.
// Each gNodeB reaches every other gNodeB through the X2 router (x2Router), so
// every pair of cells has X2: with no coverage edge, any satellite above the
// minimum elevation can become a handover target. The handover itself is
// decided and prepared without X2. Over X2 the old cell forwards the downlink
// packets that reach it from the handover command on, and an End Marker; the
// new cell holds them until the UE has arrived. What the old cell had already
// queued for the UE is not forwarded: it keeps sending it during the
// handover's execution (50 ms) and deletes the rest when it releases the UE.
//
// The cell IDs follow the paper's serving-cell plots: TN2 is cell 1,
// LEOK is cell K+1, LEO[i] is cell i+11 up to i = 10 and
// cell i+12 from i = 11 (cells 23..33, added so that the 90 s runs always
// have a satellite overhead); TN1 is cell 22.
// UE node IDs are assigned by Simu5G from 1025 upwards and cannot collide with
// these.
//
network ItNtnSlicingNetwork
{
    parameters:
        int numEmbbUes = default(16);
        int numMmtcUes = default(48);
        // the first numEmbbStatic / numMmtcStatic UEs of each population are
        // stationary, the others mobile. No module reads these two values:
        // the mobility lines of omnetpp.ini use its iteration variables of the
        // same names, so the values only document the populations
        int numEmbbStatic = default(4);
        int numMmtcStatic = default(36);
        // Simu5G background cells: interferers only (a scheduler and its own
        // traffic, no UE can attach); none unless a configuration sets them
        int numBgCells = default(0);
        @display("bgb=1174,763");

    submodules:
        channelControl: LteChannelControl {
            @display("p=68,25;is=s");
        }
        visualizer: IntegratedCanvasVisualizer {
            @display("p=182,25;is=s");
        }
        routingRecorder: RoutingTableRecorder {
            @display("p=304,25;is=s");
        }
        configurator: Ipv4NetworkConfigurator {
            @display("p=436,25;is=s");
        }
        ipv6Configurator: <default("")> like IL3NetworkConfigurator if typename != "" {
            @display("p=579,25;is=s");
        }
        carrierAggregation: CarrierAggregation {
            @display("p=729,25;is=s");
        }
        binder: Binder {
            @display("p=844,25;is=s");
        }
        coreControl: CoreControl {
            @display("p=945,25;is=s");
        }
        bearerConfigurator: BearerConfigurator {
            @display("p=1079,25;is=s");
        }

        //# data network and 5G core
        // serverOne: eMBB traffic source; serverMmtc: mMTC traffic source
        serverOne: StandardHost {
            @display("p=50,100;is=n;i=device/server");
        }
        serverMmtc: StandardHost {
            @display("p=64,209;is=n;i=device/server");
        }
        routerOne: Router {
            @display("p=150,135;i=device/smallrouter");
        }
        x2Router: Router {
            @display("p=580,450;i=device/smallrouter");
        }
        upf: Upf {
            @display("p=250,135");
        }
        iUpf1: Upf {
            @display("p=650,100");
        }
        iUpf2: Upf {
            @display("p=650,155");
        }
        iUpf3: Upf {
            @display("p=650,210");
        }
        iUpf4: Upf {
            @display("p=650,265");
        }
        iUpf5: Upf {
            @display("p=650,320");
        }
        iUpf6: Upf {
            @display("p=650,375");
        }
        iUpf7: Upf {
            @display("p=650,430");
        }
        iUpf8: Upf {
            @display("p=650,485");
        }
        iUpf9: Upf {
            @display("p=650,540");
        }
        iUpfTN2: Upf {
            @display("p=350,370");
        }
        iUpfLEO[22]: Upf {
            @display("p=650,613,matrix,2,50,44");
        }
        iUpfTN1: Upf {
            @display("p=350,260");
        }

        //# terrestrial gNodeBs: TN1 (cell 22), TN2 (cell 1)
        TN1: gNodeB {
            macNodeId = 22;
            @display("p=450,260;is=l");
        }
        TN2: gNodeB {
            macNodeId = 1;
            @display("p=450,370;is=l");
        }

        //# LEO satellite gNodeBs (cells 2..21 and 23..33)
        LEO1: gNodeB {
            macNodeId = 2;
            @display("p=870,100;i=device/satellite;is=l");
        }
        LEO2: gNodeB {
            macNodeId = 3;
            @display("p=870,155;i=device/satellite;is=l");
        }
        LEO3: gNodeB {
            macNodeId = 4;
            @display("p=870,210;i=device/satellite;is=l");
        }
        LEO4: gNodeB {
            macNodeId = 5;
            @display("p=870,265;i=device/satellite;is=l");
        }
        LEO5: gNodeB {
            macNodeId = 6;
            @display("p=870,320;i=device/satellite;is=l");
        }
        LEO6: gNodeB {
            macNodeId = 7;
            @display("p=870,385;i=device/satellite;is=l");
        }
        LEO7: gNodeB {
            macNodeId = 8;
            @display("p=870,440;i=device/satellite;is=l");
        }
        LEO8: gNodeB {
            macNodeId = 9;
            @display("p=870,495;i=device/satellite;is=l");
        }
        LEO9: gNodeB {
            macNodeId = 10;
            @display("p=870,550;i=device/satellite;is=l");
        }
        LEO[22]: gNodeB {
            macNodeId = index < 11 ? 11 + index : 12 + index;   // 22 is TN1
            @display("p=869,617,matrix,2,55,44;i=device/satellite;is=l");
        }

        //# slice UE populations (sizes set by numEmbbUes and numMmtcUes)
        ueEmbb[numEmbbUes]: NrUe {
            @display("p=300,470,matrix,8,30,25");
        }
        ueMmtc[numMmtcUes]: NrUe {
            @display("p=300,560,matrix,12,25,20");
        }

        //# interfering background cells (numBgCells, default none)
        bgCell[numBgCells]: BackgroundCell {
            @display("p=300,650,row,30;is=s");
        }

    connections:
        //# data network
        serverOne.pppg++ <--> Eth10G <--> routerOne.pppg++;
        serverMmtc.pppg++ <--> Eth10G <--> routerOne.pppg++;
        routerOne.pppg++ <--> Eth10G <--> upf.dnPppg;

        //# 5G core: anchor UPF -> intermediate UPFs -> gNodeBs
        upf.pppg++ <--> Eth10G <--> iUpf1.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf2.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf3.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf4.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf5.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf6.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf7.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf8.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpf9.pppg++;
        upf.pppg++ <--> Eth10G <--> iUpfTN2.pppg++;
        iUpf1.pppg++ <--> Eth10G <--> LEO1.ppp;
        iUpf2.pppg++ <--> Eth10G <--> LEO2.ppp;
        iUpf3.pppg++ <--> Eth10G <--> LEO3.ppp;
        iUpf4.pppg++ <--> Eth10G <--> LEO4.ppp;
        iUpf5.pppg++ <--> Eth10G <--> LEO5.ppp;
        iUpf6.pppg++ <--> Eth10G <--> LEO6.ppp;
        iUpf7.pppg++ <--> Eth10G <--> LEO7.ppp;
        iUpf8.pppg++ <--> Eth10G <--> LEO8.ppp;
        iUpf9.pppg++ <--> Eth10G <--> LEO9.ppp;
        iUpfTN2.pppg++ <--> Eth10G <--> TN2.ppp;
        upf.pppg++ <--> Eth10G <--> iUpfTN1.pppg++;
        iUpfTN1.pppg++ <--> Eth10G <--> TN1.ppp;
        for i=0..21 {
            upf.pppg++ <--> Eth10G <--> iUpfLEO[i].pppg++;
            iUpfLEO[i].pppg++ <--> Eth10G <--> LEO[i].ppp;
        }

        // Route handover traffic between any pair of gNodeBs over X2.
        TN1.x2++ <--> Eth10G <--> x2Router.pppg++;
        TN2.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO1.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO2.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO3.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO4.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO5.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO6.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO7.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO8.x2++ <--> Eth10G <--> x2Router.pppg++;
        LEO9.x2++ <--> Eth10G <--> x2Router.pppg++;
        for i=0..21 {
            LEO[i].x2++ <--> Eth10G <--> x2Router.pppg++;
        }
}

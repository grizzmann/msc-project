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
import simu5g.nodes.NrUe;
import simu5g.nodes.Upf;
import simu5g.nodes.gNodeB;
import simu5g.world.radio.LteChannelControl;

//
// Integrated terrestrial / non-terrestrial (IT-NTN) access network of the paper:
// three terrestrial gNodeBs with non-overlapping coverage, 20 LEO satellite
// gNodeBs (satellite1..satellite9 and satelliteExtra[0..10]) bridging the gaps
// between them, and two UE populations served by a 5G core:
//
//   ueEmbb[0..numEmbbUes-1]  eMBB slice UEs
//   ueMmtc[0..numMmtcUes-1]  mMTC slice UEs
//
// Terrestrial cells (TN), 6 km apart along y = 1 km, each with a 2.5 km
// coverage radius, so no two of them overlap:
//
//   TN1  groundBSWest  cell 22  x = 67 km
//   TN2  groundBSOne   cell 1   x = 73 km
//   TN3  groundBSEast  cell 23  x = 79 km
//
// The data network (serverOne for eMBB traffic and serverMmtc for mMTC traffic,
// behind routerOne) reaches the anchor UPF (upf),
// which serves every gNodeB through an intermediate UPF of its own: iUpf1..iUpf9
// and iUpfExtra[0..10] for satellites; iUpfWest, iUpf10 and iUpfEast for TN1,
// TN2 and TN3. X2 links join every terrestrial cell to every satellite, and
// satellites up to two positions apart: these are the pairs whose coverage can
// overlap, allowing TN<->NTN and NTN<->NTN handovers. The terrestrial cells are
// not joined to each other, since their coverage never overlaps.
//
// The cell IDs follow the paper's serving-cell plots: groundBSOne is cell 1,
// satelliteK is cell K+1 and satelliteExtra[i] is cell i+11; the two terrestrial
// cells added after them are cells 22 and 23. UE node IDs are assigned by
// Simu5G from 1025 upwards and cannot collide with these.
//
network ItNtnSlicingNetwork
{
    parameters:
        int numEmbbUes = default(16);
        int numMmtcUes = default(48);
        // the first numEmbbStatic / numMmtcStatic UEs of each population are
        // stationary, the others mobile (used by the mobility configuration)
        int numEmbbStatic = default(4);
        int numMmtcStatic = default(36);
        @display("bgb=1490,841");

    submodules:
        channelControl: LteChannelControl {
            @display("p=111,46;is=s");
        }
        visualizer: IntegratedCanvasVisualizer {
            @display("p=111,108;is=s");
        }
        routingRecorder: RoutingTableRecorder {
            @display("p=111,168;is=s");
        }
        configurator: Ipv4NetworkConfigurator {
            @display("p=111,227;is=s");
        }
        ipv6Configurator: <default("")> like IL3NetworkConfigurator if typename != "" {
            @display("p=111,287;is=s");
        }
        carrierAggregation: CarrierAggregation {
            @display("p=111,349;is=s");
        }
        binder: Binder {
            @display("p=111,407;is=s");
        }
        coreControl: CoreControl {
            @display("p=111,468;is=s");
        }
        bearerConfigurator: BearerConfigurator {
            @display("p=111,530;is=s");
        }

        //# data network and 5G core
        // serverOne: eMBB traffic source; serverMmtc: mMTC traffic source
        serverOne: StandardHost {
            @display("p=251,409;is=n;i=device/server");
        }
        serverMmtc: StandardHost {
            @display("p=251,489;is=n;i=device/server");
        }
        routerOne: Router {
            @display("p=372,409;i=device/smallrouter");
        }
        upf: Upf {
            @display("p=491,409");
        }
        iUpf1: Upf {
            @display("p=631,649");
        }
        iUpf2: Upf {
            @display("p=631,588");
        }
        iUpf3: Upf {
            @display("p=631,530");
        }
        iUpf4: Upf {
            @display("p=631,469");
        }
        iUpf5: Upf {
            @display("p=631,409");
        }
        iUpf6: Upf {
            @display("p=631,349");
        }
        iUpf7: Upf {
            @display("p=631,289");
        }
        iUpf8: Upf {
            @display("p=631,228");
        }
        iUpf9: Upf {
            @display("p=631,170");
        }
        iUpf10: Upf {
            @display("p=631,108");
        }
        iUpfExtra[11]: Upf {
            @display("p=700,80,column,30");
        }
        iUpfWest: Upf {
            @display("p=631,770");
        }
        iUpfEast: Upf {
            @display("p=631,710");
        }

        //# terrestrial gNodeBs: TN1 (cell 22), TN2 (cell 1), TN3 (cell 23)
        groundBSWest: gNodeB {
            macNodeId = 22;
            @display("p=820,770;is=l");
        }
        groundBSOne: gNodeB {
            macNodeId = 1;
            @display("p=906,770;is=l");
        }
        groundBSEast: gNodeB {
            macNodeId = 23;
            @display("p=992,770;is=l");
        }

        //# LEO satellite gNodeBs (cells 2..21)
        satellite1: gNodeB {
            macNodeId = 2;
            @display("p=1271,689;i=device/satellite;is=l");
        }
        satellite2: gNodeB {
            macNodeId = 3;
            @display("p=1271,619;i=device/satellite;is=l");
        }
        satellite3: gNodeB {
            macNodeId = 4;
            @display("p=1271,549;i=device/satellite;is=l");
        }
        satellite4: gNodeB {
            macNodeId = 5;
            @display("p=1271,479;i=device/satellite;is=l");
        }
        satellite5: gNodeB {
            macNodeId = 6;
            @display("p=1271,409;i=device/satellite;is=l");
        }
        satellite6: gNodeB {
            macNodeId = 7;
            @display("p=1271,339;i=device/satellite;is=l");
        }
        satellite7: gNodeB {
            macNodeId = 8;
            @display("p=1271,269;i=device/satellite;is=l");
        }
        satellite8: gNodeB {
            macNodeId = 9;
            @display("p=1271,199;i=device/satellite;is=l");
        }
        satellite9: gNodeB {
            macNodeId = 10;
            @display("p=1271,129;i=device/satellite;is=l");
        }
        satelliteExtra[11]: gNodeB {
            macNodeId = 11 + index;
            @display("p=1350,80,column,30;i=device/satellite;is=l");
        }

        //# slice UE populations (sizes set by numEmbbUes and numMmtcUes)
        ueEmbb[numEmbbUes]: NrUe {
            @display("p=820,80,matrix,8,40,40");
        }
        ueMmtc[numMmtcUes]: NrUe {
            @display("p=820,200,matrix,8,40,40");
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
        upf.pppg++ <--> Eth10G <--> iUpf10.pppg++;
        iUpf1.pppg++ <--> Eth10G <--> satellite1.ppp;
        iUpf2.pppg++ <--> Eth10G <--> satellite2.ppp;
        iUpf3.pppg++ <--> Eth10G <--> satellite3.ppp;
        iUpf4.pppg++ <--> Eth10G <--> satellite4.ppp;
        iUpf5.pppg++ <--> Eth10G <--> satellite5.ppp;
        iUpf6.pppg++ <--> Eth10G <--> satellite6.ppp;
        iUpf7.pppg++ <--> Eth10G <--> satellite7.ppp;
        iUpf8.pppg++ <--> Eth10G <--> satellite8.ppp;
        iUpf9.pppg++ <--> Eth10G <--> satellite9.ppp;
        iUpf10.pppg++ <--> Eth10G <--> groundBSOne.ppp;
        upf.pppg++ <--> Eth10G <--> iUpfWest.pppg++;
        iUpfWest.pppg++ <--> Eth10G <--> groundBSWest.ppp;
        upf.pppg++ <--> Eth10G <--> iUpfEast.pppg++;
        iUpfEast.pppg++ <--> Eth10G <--> groundBSEast.ppp;
        for i=0..10 {
            upf.pppg++ <--> Eth10G <--> iUpfExtra[i].pppg++;
            iUpfExtra[i].pppg++ <--> Eth10G <--> satelliteExtra[i].ppp;
        }

        // X2: every satellite passes over all three terrestrial cells, so each
        // terrestrial cell is joined to every satellite. No terrestrial-to-
        // terrestrial X2: the terrestrial cells never overlap.
        groundBSWest.x2++ <--> Eth10G <--> satellite1.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite2.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite3.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite4.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite5.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite6.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite7.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite8.x2++;
        groundBSWest.x2++ <--> Eth10G <--> satellite9.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite1.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite2.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite3.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite4.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite5.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite6.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite7.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite8.x2++;
        groundBSOne.x2++ <--> Eth10G <--> satellite9.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite1.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite2.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite3.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite4.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite5.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite6.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite7.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite8.x2++;
        groundBSEast.x2++ <--> Eth10G <--> satellite9.x2++;
        for i=0..10 {
            groundBSWest.x2++ <--> Eth10G <--> satelliteExtra[i].x2++;
            groundBSOne.x2++ <--> Eth10G <--> satelliteExtra[i].x2++;
            groundBSEast.x2++ <--> Eth10G <--> satelliteExtra[i].x2++;
        }

        // Satellite footprints overlap only up to two positions apart.
        satellite1.x2++ <--> Eth10G <--> satellite2.x2++;
        satellite1.x2++ <--> Eth10G <--> satellite3.x2++;
        satellite2.x2++ <--> Eth10G <--> satellite3.x2++;
        satellite2.x2++ <--> Eth10G <--> satellite4.x2++;
        satellite3.x2++ <--> Eth10G <--> satellite4.x2++;
        satellite3.x2++ <--> Eth10G <--> satellite5.x2++;
        satellite4.x2++ <--> Eth10G <--> satellite5.x2++;
        satellite4.x2++ <--> Eth10G <--> satellite6.x2++;
        satellite5.x2++ <--> Eth10G <--> satellite6.x2++;
        satellite5.x2++ <--> Eth10G <--> satellite7.x2++;
        satellite6.x2++ <--> Eth10G <--> satellite7.x2++;
        satellite6.x2++ <--> Eth10G <--> satellite8.x2++;
        satellite7.x2++ <--> Eth10G <--> satellite8.x2++;
        satellite7.x2++ <--> Eth10G <--> satellite9.x2++;
        satellite8.x2++ <--> Eth10G <--> satellite9.x2++;
        satellite8.x2++ <--> Eth10G <--> satelliteExtra[0].x2++;
        satellite9.x2++ <--> Eth10G <--> satelliteExtra[0].x2++;
        satellite9.x2++ <--> Eth10G <--> satelliteExtra[1].x2++;
        for i=0..9 {
            satelliteExtra[i].x2++ <--> Eth10G <--> satelliteExtra[i+1].x2++;
        }
        for i=0..8 {
            satelliteExtra[i].x2++ <--> Eth10G <--> satelliteExtra[i+2].x2++;
        }
}

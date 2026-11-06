//
// Enabling Service Isolation in Integrated Terrestrial-Satellite Networks:
// a Carrier Aggregation Approach -- single-cell isolation network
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
// Single-cell isolation network for the cross-slice experiments (isolation.ini):
// the terrestrial cell TN2 of ItNtnSlicingNetwork (groundBSOne, cell 1) alone,
// with the same data network, 5G core, servers and UE populations, and no
// satellites, no other terrestrial cells and no X2. With every UE stationary in
// this cell, there is no mobility, no handover and no satellite link: whatever
// one slice's load does to the other slice here happens inside one gNodeB
// (its two carriers, scheduler, H-ARQ and uplink control) or in the shared core
// and data network.
//
// The module names are those of ItNtnSlicingNetwork, so omnetpp.ini's settings
// and the analysis scripts apply unchanged; the UPF is connected to the gNodeB
// directly (no intermediate UPF).
//
network SingleCellSlicingNetwork
{
    parameters:
        int numEmbbUes = default(16);
        int numMmtcUes = default(48);
        int numEmbbStatic = default(16);
        int numMmtcStatic = default(48);
        @display("bgb=1000,600");

    submodules:
        channelControl: LteChannelControl {
            @display("p=80,46;is=s");
        }
        visualizer: IntegratedCanvasVisualizer {
            @display("p=80,108;is=s");
        }
        routingRecorder: RoutingTableRecorder {
            @display("p=80,168;is=s");
        }
        configurator: Ipv4NetworkConfigurator {
            @display("p=80,227;is=s");
        }
        ipv6Configurator: <default("")> like IL3NetworkConfigurator if typename != "" {
            @display("p=80,287;is=s");
        }
        carrierAggregation: CarrierAggregation {
            @display("p=80,349;is=s");
        }
        binder: Binder {
            @display("p=80,407;is=s");
        }
        coreControl: CoreControl {
            @display("p=80,468;is=s");
        }
        bearerConfigurator: BearerConfigurator {
            @display("p=80,530;is=s");
        }

        //# data network and 5G core
        serverOne: StandardHost {
            @display("p=220,250;is=n;i=device/server");
        }
        serverMmtc: StandardHost {
            @display("p=220,350;is=n;i=device/server");
        }
        routerOne: Router {
            @display("p=340,300;i=device/smallrouter");
        }
        upf: Upf {
            @display("p=460,300");
        }

        //# the terrestrial gNodeB TN2 (cell 1)
        groundBSOne: gNodeB {
            macNodeId = 1;
            @display("p=600,300;is=l");
        }

        //# slice UE populations
        ueEmbb[numEmbbUes]: NrUe {
            @display("p=720,80,matrix,8,30,30");
        }
        ueMmtc[numMmtcUes]: NrUe {
            @display("p=720,250,matrix,8,30,30");
        }

    connections:
        serverOne.pppg++ <--> Eth10G <--> routerOne.pppg++;
        serverMmtc.pppg++ <--> Eth10G <--> routerOne.pppg++;
        routerOne.pppg++ <--> Eth10G <--> upf.dnPppg;
        upf.pppg++ <--> Eth10G <--> groundBSOne.ppp;
}

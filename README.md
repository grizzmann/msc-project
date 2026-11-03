# NTN carrier-aggregation slicing simulation

This is a NED/INI-only OMNeT++ project. It depends on OMNeT++ 6.4, INET
4.7, and the adjacent Simu5G checkout, including its `NtnChannelModel` and
multi-carrier beacon implementation. The model uses APIs from that checkout;
other Simu5G versions may not provide the same parameters or behavior.

`simulations/ItNtnSlicingNetwork.ned` defines one ground gNodeB, 20 satellite
gNodeBs, 25 UEs, a data network and 5G core. X2 links connect each satellite
to the ground cell and to satellites up to two positions away: with 24 km
spacing and approximately 25 km footprints, only those satellite footprints
can overlap. This reduces the X2 topology to 57 links.
`simulations/omnetpp.ini` configures mobility, traffic, carrier assignment,
handover, channel models and recording. `simulations/demo.xml` supplies IP
addressing. The five eMBB UEs (`ue1`–`ue4` and `ue25`) receive CBR traffic;
the 20 mMTC UEs (`ue5`–`ue24`) receive bursty UDP traffic. These are
carrier-based groups, not a complete 5G network slicing implementation.

The runnable configurations are `Baseline1` (one 2595 MHz carrier), `Baseline2`
(3900 MHz n77 for eMBB and 2595 MHz n38 for mMTC), and `Proposed` (the same
two-carrier setup). Each carrier uses 60 kHz subcarrier spacing, 51 RBs
(40 MHz nominal channel bandwidth) and TDD. Simu5G uses a fixed per-slot split
of 7 downlink and 7 uplink symbols here; this is a simplified TDD model, not
a complete NR frame or guard-period configuration.

These n38 and n77 terrestrial bands are also applied to the satellite cells as
research assumptions, not as standardized NTN band allocations. Simu5G uses
its TR 38.811 S-band tables for both frequencies, an approximation that should
be considered when interpreting the satellite results.

In the current Simu5G checkout, the PHY broadcasts
handover beacons on all configured carriers. Thus `Baseline2` and `Proposed`
currently have the same behavior; they cannot establish the intended
anchor-only versus multi-carrier comparison without a separate anchor-only
beacon implementation.

Run from `simulations` after making the OMNeT++ binaries available on `PATH`:

```sh
./run -u Cmdenv -c Baseline1
./run -u Cmdenv -c Baseline2
./run -u Cmdenv -c Proposed
```

The launcher defaults to sibling directories `Simu5G` and `inet-4.7.0`;
set `SIMU5G_ROOT` and `INET_ROOT` to use other installations. Results are
written under `simulations/results/` by default. The `antennGainEnB` spelling
in the INI is the parameter name declared by this Simu5G checkout.

For eMBB, `cbrReceivedThroughput` is emitted once at the end of a run. Use the
`cbrReceivedBytes` vector to calculate throughput over shorter time windows.

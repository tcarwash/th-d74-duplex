# Cross-thread synchronization, 2026-12-15 23:32 UTC
Reviewed shared upstream audit 00a5a4240e057a17f9f82f2b5ce8b5302edb9a2e;
no merge. Workbench has active local changes; leave untouched.
D75 reference pinned 87501edfd61b74f086fec9ea3e71fccbe38f9219.
Latest inspected two-pass receipt (15:21 local) reports original stock
D74 25,754,133 steps and 2,709 NOR program transactions on first pass;
second pass reused hash-verified virtual settings, reaches 14,005,123
steps and faults at unmapped DSP L2 write 11800000, PC C001ACF4.
This supersedes earlier PSC0 module9 blocker in crosswalk note, not
full boot or C674x execution. Emulator team continues independently.
Current duplex implications:
- Upstream RF-inhibit logical TX is a useful separate test-harness lead.
  Its interlocks, carrier leakage, transitions and races are not yet
  independently qualified. No live use or patch copied here.
- Dual DV contexts and per-band mixer flags add useful diagnostic fields,
  not proof of cross-band duplex RF. Verified mute getters in local listing.
- Upstream 64KiB candidate DDR memory is not reserved for these diagnostics;
  audit overlap, lifetime, cache and timing before allocation.
- Alternative Band-B receive / analog mic may avoid shared ADC on paper.
  RF/VCO path feasibility unknown; initial A RX/B TX scope unchanged.
- v19 existing feeder hook can be reused for comparison but not sole source
  of truth during audio loss. New standalone snapshot primitive in telemetry/.
- Native satellite application deferred per roadmap, separate from duplex.
Point-in-time hashes in cross-thread-research-20261215T2332Z.json.
For future offline passes, refresh upstream audit and emulator receipts
before choosing implementation changes. Do not overwrite active projects.

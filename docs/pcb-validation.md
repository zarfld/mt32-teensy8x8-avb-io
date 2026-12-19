# Repository-wide PCB continuous integration

The [PCB validation workflow](../.github/workflows/pcb-validation.yml) runs automatically on every push to GitHub and on every pull request. No contributor needs to run KiCad or an assistant to trigger validation. A local Git commit alone is not visible to GitHub until pushed.

## Architecture

The [PCB project registry](../hardware/pcb-projects.json) is the single source of truth for the boards and their checks. The discovery job validates it and emits a dynamic GitHub Actions matrix. Each registered PCB receives independent reference and native validation jobs. Matrix jobs do not cancel other projects on failure. The common workflow also runs all validator unit and negative tests and exposes one stable aggregate status, `PCB validation gate`.

All PCB projects receive the same version-pinned KiCad ERC, DRC with zone refill, schematic-to-PCB parity, and XML netlist export. The shared runner dispatches the board-specific Python check modules listed in the registry. A check must return exit code zero **and** write a fresh valid PASS report. Missing artifacts, omitted required checks, failed tests and malformed reports fail the gate. Digital validation does not assert physical acceptance.

## Adding a PCB

All internally developed PCB projects live below `hardware/`. Give each PCB its own non-nested project directory and register the stem before adding design files. The registry includes planned boards as well as implemented designs, so a not-yet-authored project is BLOCKED rather than silently omitted.

For example, to add an input-pad board:

```json
{
  "id": "input-pad",
  "project": "hardware/input-pad/kicad/input-pad",
  "submodules": [],
  "reference_checks": [],
  "design_checks": [
    {
      "id": "attenuator-netlist",
      "script": "scripts/validate_input_pad.py",
      "args": ["design"]
    }
  ]
}
```

This example is illustrative, not an actual registered input-pad project. Register new projects in the existing array only when they enter development and supply the named script. No workflow or shared runner changes are needed. Discovery rejects unregistered project/PCB files and schematics outside registered project directories; additional hierarchical sheets inside the project directory are allowed. Each registry entry must have at least one design check. An empty reference-test list explicitly means no reference tests are applicable.

## Project-specific check interface

Every Python check accepts these automatically supplied arguments:

- `--root`: repository checkout directory.
- `--project`: registered project stem, relative to the repository.
- `--report`: absolute destination for a fresh JSON result.
- `--netlist`: absolute path to the native KiCad XML export, supplied only during the design phase.

Additional command arguments (such as a phase or test group) can be selected in the registry. Tests may consume project-local contracts, reference CAD, or additional design evidence. They are executed as argument lists without a shell. Register multiple independent checks to obtain individual pass/fail results.

A successful check writes a JSON report with `"status": "PASS"` and `"physical_acceptance": false`, plus any evidence needed for review. A failed or blocked check returns a nonzero exit code and records its reason. The runner checks both exit code and report status. Add tests for the validator itself under `scripts/tests/`; all such tests run automatically.

## Evidence and gate

Each matrix job uploads its own artifacts from `output/pcb-validation/<project-id>/<phase>/`, including native reports, netlist, script logs and summaries. The aggregate gate requires registry discovery, unit/negative tests and both validation matrices to succeed; no skipped or cancelled job can satisfy it. Branch protection is a separate repository setting; this workflow does not modify it.

The MT32 interposer's existing [board-specific contract and checks](../hardware/interposer/validation/README.md) remain applicable. Its source pin mapping and physical-verification constraints are unchanged.

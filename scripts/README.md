# Scripts

This directory contains automation and is intended for additional helper scripts, such as:

- I2C register dump / codec diagnostic scripts.
- Logic analyser export parsers.
- BOM generation helpers.
- KiCad automation scripts.

## Guidelines

- Scripts should be well-commented and include a usage example.
- Prefer Python 3 for portability.
- Do not include scripts that require proprietary tools not available to contributors.
- Do not commit scripts that contain credentials, API keys, or other secrets.

## Interposer validation

See the [repository-wide PCB CI](../docs/pcb-validation.md) for project registration, automatic test dispatch and evidence, and the [interposer verification gates](../hardware/interposer/validation/README.md) for board-specific requirements.

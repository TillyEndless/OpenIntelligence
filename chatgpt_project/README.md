# ChatGPT Project Setup

## Create the Project
1. In ChatGPT, create a Project named **Open Intelligence**.
2. Open Project settings and paste the complete contents of `PROJECT_INSTRUCTIONS.md` into Project instructions.
3. Upload the files listed below as Project files. Preserve folder paths in filenames if ChatGPT's uploader does not support directories (for example `skill__claim_verifier.md`).
4. Start a new chat inside the Project and use the first experiment prompt in `../experiments/v0.1/experiment_protocol.md`.

## Upload these reference files
- `../instructions/research_protocol.md`
- `../config/sources.yaml`
- `../config/search_budget.yaml`
- `../schemas/search_result.schema.json`
- `../schemas/claim.schema.json`
- `../schemas/evidence.schema.json`
- `../schemas/research_report.schema.json`
- All seven `../skills/*/SKILL.md` files
- `../experiments/v0.1/experiment_protocol.md`

## Important limitation
The Project is configured through the ChatGPT UI; Desktop Commander can prepare and validate the files on the Mac but cannot create a ChatGPT Project or upload Project files through a documented local filesystem interface. Do not store login cookies or attempt browser automation to bypass this boundary.

## First chat prompt
Read the project instructions and reference files. Execute the V0.1 experiment in `experiments/v0.1/experiment_protocol.md`. First perform a source-access audit across all nine configured platforms. Then run the bounded deep-research protocol, preserve query/source/claim/evidence ledgers, and write the report into the repository's `experiments/v0.1/results/` directory. Never invent source coverage or evidence.

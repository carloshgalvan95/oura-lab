# Security

## Reporting

Please report a vulnerability in private. Use GitHub private vulnerability reporting on this repository:

https://github.com/carloshgalvan95/oura-lab/security/advisories/new

If that page is unavailable, email carloshgalvan95@gmail.com. Do not open a public issue for a secret, a token, or a health-data leak. Do not paste the secret into the report if you can point at the commit instead.

## Secrets

This repository is public. I do not commit tokens, client secrets, API keys, private keys, or session files.

- `.env` is gitignored. `.env.example` lists the variable names with empty values.
- Database files, brief exports, and agenda exports are gitignored.
- Pre-commit runs gitleaks and a hook that blocks forbidden file types.
- CI scans the full git history on every pull request and every push.

If a secret reaches git history, I rotate it first, then remove it from history. Deleting the file in a later commit is not enough.

`make secrets` runs gitleaks locally when the binary is installed. I run that scan myself. It reads this repository and does not need an API token.

The private data directory stays outside the repository. I set it with `OURA_DATA_DIR` and I do not write the real path here.

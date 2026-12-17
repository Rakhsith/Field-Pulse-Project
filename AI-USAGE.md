# Development Assistance

## Tools used
- AI-assisted planning and implementation support.

## What AI helped with
- Initial project structure and UI scaffolding.
- Drafting CSV ingestion and database initialization.
- Drafting visit capture and browser geolocation logic.
- README and project documentation.

## Specific AI error caught and corrected
The initial dashboard implementation risked treating outlets with no billing records as confirmed dormant outlets. That conclusion is not supported by the supplied CSVs: missing billing history may also reflect incomplete data. I changed the interface and README to label the list as an attention/review queue and explicitly state that no billing record is not proof of dormancy.

## Verification performed
Validate CSV row counts, outlet lookups, billing totals, visit form submission, GPS permission behavior, and application health checks. Record only tests that were actually performed.

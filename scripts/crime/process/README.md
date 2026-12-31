Crime Data — Processing and Labelling

This directory contains processing-stage scripts and documentation for preparing news articles for the ROUTIQ crime-data pipeline.

The intended processing stages include article classification, geographical validation, incident extraction, geocoding, deduplication, and preparation of spatial crime observations.

Not all stages have been implemented yet.

Directory contents

Script

Purpose

export_labels.py

Creates a reproducible sample of successfully extracted articles for manual annotation.

Data locations

Resource

Location

Input article database

data/news/working/articles.db

Original annotation sample

data/news/labels/labels.csv

Corrected annotation sample

data/news/labels/labels_done.csv

1. Label export

export_labels.py exports successfully extracted articles from the main SQLite database.

Dependencies

pip install pandas

Commands

# Export the default 50-row sample
py scripts/crime/process/export_labels.py --output data/news/labels/new_sample.csv

# Export a larger sample
py scripts/crime/process/export_labels.py --sample 100 --output data/news/labels/sample_100.csv

The script:

Reads records with status = 'ok'.

Orders records by URL before sampling.

Uses a fixed random seed (1) for reproducibility.

Adds empty annotation columns.

Writes UTF-8 with BOM for spreadsheet compatibility.

Refuses to overwrite an existing output unless explicitly permitted.

Do not overwrite labels_done.csv. It contains manually corrected annotations.

2. Annotation schema

The current annotation fields are:

Field

Meaning

url

Original article URL.

title

Extracted article headline.

text

Extracted article text.

is_incident

Whether the article describes an actual incident.

in_chennai

Whether the incident falls within the project's accepted geographical scope.

crime_type

Normalised or provisional incident classification.

locality

Identified locality or place.

incident_date

Date the incident occurred, not merely the publication date.

event_id

Identifier grouping multiple articles about the same underlying event.

The current annotation set includes additional crime categories that still require a consistent classification taxonomy.

3. Existing manual annotation sample

Two 50-row files are preserved:

labels.csv

The earlier annotation sample.

labels_done.csv

The corrected annotation sample, including event_id.

Both files contain the same 50 article URLs.

The corrected file currently contains:

Annotation

Count

Incident = yes

35

Incident = no

15

In Chennai = yes

37

In Chennai = no

13

Two duplicate-event groups have been identified:

event_murder_guduvanchery — two articles.

event_stabbing_guindy — two articles.

These represent two underlying events, not four independent events.

The 50-row sample is an initial manually reviewed sample. It is not a representative estimate of the complete GDELT archive.

4. Geographical validation

The in_chennai field must follow the project's explicitly defined geographical inclusion policy.

Mention of Chennai in an article does not automatically make the incident geographically relevant.

The configured ROUTIQ coverage BBOX is:

(80.05, 12.83, 80.32, 13.24) in WGS84, ordered as west, south, east, north.

The BBOX defines the configured coverage extent. It must not be silently replaced by a police-jurisdiction boundary.

Locality identification and coordinate validation will be required before an article can contribute to a spatial crime layer.

5. Incident deduplication

Multiple publishers may report the same event.

Articles must not automatically be treated as independent incidents.

The current sample uses event_id to group known duplicate reports.

Future automated deduplication should consider:

Incident date.

Locality or geographical proximity.

Incident type.

Named persons or entities where appropriate.

Similarity of incident descriptions.

Deduplication should preserve source-level article records while ensuring that one underlying event is not counted multiple times in crime scoring.

6. Planned processing stages

The following are intended pipeline stages, not claims of completed implementation:

Validate article relevance and geographical inclusion.

Extract incident descriptions and event attributes.

Normalise crime categories.

Identify localities and landmarks.

Extract incident dates.

Geocode validated incident locations.

Deduplicate reports into underlying events.

Apply spatial precision and source-confidence rules.

Export validated incident observations for M2 scoring.

7. Validation requirements

Before using extracted incidents for crime scoring:

Manually review a representative article sample.

Validate incident classification and geographical inclusion.

Check incident-date extraction.

Measure duplicate-event handling.

Inspect geocoding quality.

Preserve provenance and source references.

Distinguish missing information from evidence of low crime exposure.

The existing 50-row annotation set is an initial validation asset, not sufficient by itself to establish reliable neighbourhood-level crime estimates.

8. Current limitations

The monthly volume of relevant articles is not yet established.

The labelled sample may not represent the complete archive.

Some crime categories require taxonomy normalisation.

Geocoding and spatial incident extraction remain outstanding.

Automated deduplication has not yet been implemented.

Real M2 crime scoring has not yet been integrated.
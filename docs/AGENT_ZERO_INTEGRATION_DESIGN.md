# Agent Zero Integration Design

The backend calls Agent Zero through a configurable native task adapter. Agent Zero owns planning, browser navigation, search, page extraction, terminal/code operations, projects, skills and artifacts. The adapter is not a fake agent implementation and does not synthesize progress from model text.

Activity events are normalized only from genuine lifecycle/tool hooks. Search and page retrieval adapters are separate providers and must preserve source URLs.

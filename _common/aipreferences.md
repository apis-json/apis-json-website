---
name: AIPreferences
description: 'An AIPreferences property points to a provider''s stated preferences for AI use of its content and data: training, retrieval, and use in generated answers. Registered in 0.26. It complements ContentSignal (the robots.txt directive) and AgenticAccess (whether agents may call the API).'
image: /images/security.png
url: '#'
machineReadable: true
source: ai
tags:
- AI
- Consent
- Content Policy
yaml_example: |
  - type: AIPreferences
    url: https://example.com/ai-preferences.json
---

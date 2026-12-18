---
name: APIsJSON
description: 'An APIsJSON property points to another APIs.json index: a parent company''s, a partner''s, or a separate index for another product line. Registered in 0.26, though publishers, catalogs and this project''s own tooling have used it to link indexes for years. APIsYAML is the same pointer to a YAML index, and APIsJson is accepted as an alternate spelling.'
image: /images/schema.png
url: '#'
machineReadable: true
source: commons
tags:
- Discovery
- Index
yaml_example: |
  - type: APIsJSON
    url: https://example.com/.well-known/apis.json
---

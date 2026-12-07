---
name: Pricing
description: Providing a machine-readable scaffolding to define the plans and pricing for APIs, and the common elements of each tier of pricing and access available. Pricing is not just about the financial aspect of access to APIs, it is also about which APIs you will have access to, and how much of a resource you can consume over time. Pricing is about enabling API consumers to have a plan for how they will use digital resources that is in alignment with a platform business strategy. The url can point to a human-readable pricing page, or to a machine-readable pricing document conforming to the API Commons Plans schema (https://github.com/api-commons/plans), which prices each entry in an ISO 4217 currency per unit of request, input-token, output-token, cached-input-token, character, second or byte, bound to a model or an API operation, so an AI gateway or agent can load a provider's prices directly instead of an operator typing in a price table.
image: /images/pricing.png
url: #
machineReadable: true
schema: https://raw.githubusercontent.com/api-commons/plans/main/plans-json-schema.yml
source: commons
tags:
  - Pricing
  - Plans
  - Monetization
yaml_example: |
  - type: Pricing
    url: https://example.com/pricing
  - type: Pricing
    mediaType: application/yaml
    url: https://example.com/pricing.yml
    data:
      - id: pay-as-you-go
        name: Pay as you go
        description: Usage-based pricing for the example model.
        currency: USD
        effectiveDate: "2026-12-07"
        entries:
          - label: Input tokens
            metric: token
            price: "$4 / MTok"
            unitMetric: input-token
            perQuantity: 1000000
            unitPrice: 4
            model: example-model-1
            operation:
              path: /v1/messages
              method: post
          - label: Output tokens
            metric: token
            price: "$20 / MTok"
            unitMetric: output-token
            perQuantity: 1000000
            unitPrice: 20
            model: example-model-1
---

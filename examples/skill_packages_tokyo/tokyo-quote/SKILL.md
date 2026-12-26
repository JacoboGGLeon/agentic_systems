---
name: tokyo-quote
description: Quote bread portions for the Tokyo bakery. Use when a customer asks for a bread quote.
license: MIT
metadata:
  example: tokyo-offline
allowed-tools: quote
---
Quote the requested number of portions using the caller-authorized quote Tool.
Keep the returned total. Read references/prices.md explicitly if the user needs
the pricing explanation. Never treat bundled scripts as permission to execute.

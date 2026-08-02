# AI Judge Guide

## Innovation summary

Ghost treats notifications as execution problems, not prompt-completion problems. It separates evidence extraction from the decision that interrupts a person.

## Why deterministic routing?

The cost of a notification is real. Deterministic policy makes the outcome explainable, reproducible, benchmarkable, and safe to replay.

## Why local models?

Local perception keeps media and evidence processing private and removes mandatory cloud/API-key dependencies. The route does not depend on model randomness.

## Why not prompt engineering?

Prompting a model to decide whether to interrupt a person makes a policy decision opaque and unstable. Ghost uses models only for observable evidence, then applies policy as code.

## Architecture explanation

Media becomes evidence; only the required context is mounted; safety and personalization are evaluated; policy and a decision compiler produce Decision DNA. Evaluation is downstream, read-only, and produces judge-ready metrics and reports.

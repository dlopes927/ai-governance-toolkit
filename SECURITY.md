# Security policy

## Reporting a vulnerability

Please report security issues privately, not in a public issue or pull request.

Use GitHub's private reporting: go to the **Security** tab of this repository and choose **Report a vulnerability**.

Include what you found, the steps to reproduce it, and the impact you expect. You'll get a reply within 7 days. Once a fix is released, you'll be credited in the release notes unless you'd rather not be.

## Scope

In scope: the code in this repository (the web app, file parsing and the optional Cloudflare Access check).

Out of scope: the public demo at aigov-demo.demianlopes.ca is read-only with fictional data. Please don't run automated scanners, load tests or denial-of-service tests against it.

## Supported versions

Only the latest commit on `main` gets security fixes.

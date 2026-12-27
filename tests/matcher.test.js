"use strict";
const assert = require("node:assert/strict");
const Matcher = require("../matcher.js");

const cvText = [
  "Python developer with 5 years of professional experience.",
  "Built REST APIs and data pipelines using Python and SQL.",
  "Collaborated with engineering teams on production applications."
].join(" ");
const cv = Matcher.buildCv(cvText);
const a = Matcher.analyze("Python Developer", "We need a Python developer to build REST APIs.", cv);
const b = Matcher.analyze("Python Developer", "We need a Python developer to build REST APIs.", cv);

assert.equal(a.termScore, b.termScore, "matching should be deterministic");
assert.ok(a.termScore > 0, "relevant CV should score above zero");
assert.ok(a.matched.length > 0, "matched terms should be reported");
assert.equal(Matcher.detectYears(cvText).years, 5);
assert.equal(Matcher.requiredYears("Requires 3 years of experience with Python."), 3);
assert.equal(Matcher.combine(80, 5, 5), 84);
assert.equal(Matcher.verdict(80).label, "Strong match");
const empty = Matcher.analyze("Platform Engineer", "Kubernetes experience required.", Matcher.buildCv(""));
assert.equal(empty.termScore, 0);
console.log("Matcher tests passed.");

---
disable-model-invocation: true
description: A better way to build what SPEC.md already says; no spec change, you may decline it
argument-hint: <what to rework and why>
---
/yo-rework $ARGUMENTS

A rework changes how the product is built, never what `SPEC.md` says. You may shoot it down, and you must speak up if the spec would be violated.

1. Read `SPEC.md` against the idea. Decline, writing nothing, and name the clause it would break, when the rework would change what the product does, break a rule the spec states, or touch something the spec protects: the human then goes through `/yo` and `/yo-propose` to change the spec first. Say so too, and let the human decide, when the gain is not worth the risk.
2. Otherwise run `.yo/scripts/yo new C --title "<intent: the thing reworked and why>" --scope "<the files or areas it may change>" --checked "<the spec rules you checked it against>"`. A live proposal is withdrawn by it: say so.
3. Write only under `.yo/changes/`. Never edit `SPEC.md` or the product.
4. Reply with the intent, the scope and the rules checked, and say the human types `/yo-approved` once, then `/yo-build`. It works beside a build or ship, which you never touch. Approval covers one build of that scope; never start or queue another rework yourself.

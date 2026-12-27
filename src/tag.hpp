#pragma once
// Compute all predicates once per model label. Keep the different lists
// used for ambiguity, psycholinguistic scores and frequency independent.
struct PartOfSpeech {
  bool punctuation, verb, verbal, noun, pronoun, content, function, prep,
      anyPrep, personal;
  uint8_t ambiguity, psych, context, count = 0;
  uint8_t lists[7]{};
  explicit PartOfSpeech(string_view t) {
    punctuation = t == "PU";
    verb = t == "V";
    verbal = verb || t == "PCP";
    bool verbs = verbal || t == "VAUX";
    noun = t == "N" || t == "NPROP";
    bool adj = t == "ADJ", adv = t == "ADV" || t == "PREP+ADV" || t == "PDEN";
    pronoun = t.contains("PRO") && !noun;
    content = verbs || noun || adj || adv;
    prep = t == "PREP";
    anyPrep = t.starts_with("PREP");
    personal = t == "PROPESS";
    function = pronoun || anyPrep || t == "ART" || t == "NUM" || t == "KS" ||
               t == "KC" || t == "IN" || t.starts_with("ADV-KS");
    ambiguity = verb                              ? 0
                : noun                            ? 1
                : adj                             ? 2
                : (t == "ADV" || t == "PREP+ADV") ? 3
                                                  : 4;
    // Explicit filters stay distinct from contextual lemma selection.
    psych = verb ? 0 : t == "N" ? 1 : adj ? 2 : t == "ADV" ? 3 : 5;
    context = verbs                             ? 0
              : t == "N"                        ? 1
              : adj                             ? 2
              : (t == "ADV" || t == "PREP+ADV") ? 3
              : t == "NPROP"                    ? 4
                                                : 5;
    bool keep[] = {verbs, noun, adj, adv, pronoun, content, function};
    for (int i = 0; i < 7; i++)
      if (keep[i])
        lists[count++] = i;
  }
};

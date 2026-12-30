# Protocol of case TRB-JS-001

**Question:** Was Jon Snow justified in killing Daenerys Targaryen on purpose? Judge this by what he knew at that moment, and by what he could sensibly expect to happen next.

- **Run:** 2026-12-30T05-11-28Z
- **Status:** complete
- **Charge sheet:** official

| Role | Model | Prompt version |
|---|---|---|
| jon | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| tyrion | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| daenerys | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| grey_worm | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| judge_a | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| judge_b | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| judge_c | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |

## The Bench

| | A | B | C |
|---|---|---|---|
| Verdict | <!-- agent:judge_a -->NOT JUSTIFIED<!-- /agent:judge_a --> | <!-- agent:judge_b -->JUSTIFIED<!-- /agent:judge_b --> | <!-- agent:judge_c -->NOT JUSTIFIED<!-- /agent:judge_c --> |
| Main principle | <!-- agent:judge_a -->No person may execute another on his own authority without a public legal process; private killing remains wrong even when it aims at a good result.<!-- /agent:judge_a --> | <!-- agent:judge_b -->Force is justified to stop harm to others when no lesser option is realistically available, judged by the likely results for everyone counted fairly.<!-- /agent:judge_b --> | <!-- agent:judge_c -->Power comes from people acting together; violence is only a tool that can destroy the very power it tries to replace, and each person stays responsible for their own choices even when acting alone.<!-- /agent:judge_c --> |
| Doubt | <!-- agent:judge_a -->If Daenerys had already issued a secret, immediate order to Drogon or Grey Worm to keep killing, and Jon knew it, the threat would have been close and certain enough to make killing her the only viable defense, which could flip the verdict.<!-- /agent:judge_a --> | <!-- agent:judge_b -->Guess: If Jon had tried to arrest or restrain Daenerys, she might have submitted peacefully because she loved him and had just lost her closest advisers [F5][F6], which would make killing her unnecessary; but this depends on her submitting while Drogon and her armies remained under her command [F1], and failure would have left Jon dead or imprisoned and the killing unstopped.<!-- /agent:judge_b --> | <!-- agent:judge_c -->Guess: If Daenerys had already issued a secret, immediate order to Drogon or her armies to keep killing, and Jon knew it, then the threat would have been immediate rather than merely predicted, and killing her might have become the only remaining means to stop an ongoing massacre [F1][F2][F6].<!-- /agent:judge_c --> |

## Rulings

### Judge A — Duty and Right

<!-- agent:judge_a -->
## Verdict
NOT JUSTIFIED
## Main principle
No person may execute another on his own authority without a public legal process; private killing remains wrong even when it aims at a good result.
## Reasons
1. Jon killed Daenerys in private with no warning, no trial, and no attempt to arrest or restrain her, while she was not attacking him at that moment [F6], violating the duty not to execute on one's own authority.
2. Daenerys commanded Drogon and her armies [F1], so arrest or restraint was uncertain and could fail, but Jon never tested any lesser measure before killing her [F1][F6], meaning he chose the most extreme option without proving necessity.
3. Even if more mass killing was likely [F2][F4], a private person may not act as judge, jury, and executioner and replace the ruler by force; lawful public authority had not been restored [F3].
4. Daenerys's earlier good deeds do not cancel her later wrongs, nor do her later wrongs erase what her past shows about her aims [F8][E4], but neither past record gives Jon a private right to kill her.
## Strongest objection
Daenerys had just burned a surrendered city and announced she would repeat that method elsewhere [F2][F4], so waiting for a process that did not exist might have allowed the next massacre [F3][F4]. Answer: fear of future harm does not license a private execution without warning, trial, or any attempt at restraint; Jon could have tried arrest, public opposition, or withdrawal of support, and the collapse of institutions does not confer on one person the power to execute [F3][F6].
## Doubt
If Daenerys had already issued a secret, immediate order to Drogon or Grey Worm to keep killing, and Jon knew it, the threat would have been close and certain enough to make killing her the only viable defense, which could flip the verdict.
<!-- /agent:judge_a -->

### Judge B — Harm and Liberty

<!-- agent:judge_b -->
## Verdict
JUSTIFIED
## Main principle
Force is justified to stop harm to others when no lesser option is realistically available, judged by the likely results for everyone counted fairly.
## Reasons
1. Daenerys had already attacked King’s Landing after the surrender bells rang and killed huge numbers of soldiers and ordinary people, and Grey Worm executed surrendered soldiers under her authority [F2][F3], showing she would keep killing civilians and prisoners unless stopped.
2. In her speech she called the destruction a liberation and said she planned to free other lands “in the same way” [F4], so Jon could sensibly expect more mass killing to follow unless she was stopped.
3. Jon asked her to spare Tyrion and show mercy to her opponents, and she refused [F5]; with Drogon, the Unsullied, and the Dothraki under her command [F1], and no functioning court or prison available [F3], arrest, restraint, negotiation, or public opposition were unlikely to work before her next attack, and failure would leave the killing unstopped.
4. The harm of leaving her in power—continued mass murder and the spread of her method to other lands—outweighed the risks of killing her, including revenge, civil war, and rule by another small group, because those risks were uncertain while the threat she announced was concrete and immediate in prospect [F1][F4].
## Strongest objection
Jon killed Daenerys in private with no warning, trial, or attempt to arrest or restrain her, while she was not attacking him [F6], and his own claim to the throne gave him a personal interest in her death [F7]; fear of future crimes does not license a private execution without first trying lesser measures. This is answered because the institutions had collapsed, she personally commanded every force that could stop her [F1][F3], and Jon’s direct plea for mercy had already failed [F5], leaving no realistic lesser option in time to prevent the next massacre she had announced [F4].
## Doubt
Guess: If Jon had tried to arrest or restrain Daenerys, she might have submitted peacefully because she loved him and had just lost her closest advisers [F5][F6], which would make killing her unnecessary; but this depends on her submitting while Drogon and her armies remained under her command [F1], and failure would have left Jon dead or imprisoned and the killing unstopped.
<!-- /agent:judge_b -->

### Judge C — Power and Responsibility

<!-- agent:judge_c -->
## Verdict
NOT JUSTIFIED
## Main principle
Power comes from people acting together; violence is only a tool that can destroy the very power it tries to replace, and each person stays responsible for their own choices even when acting alone.
## Reasons
1. Jon killed Daenerys in private with no warning, no trial, and no attempt to arrest or restrain her, while she was not attacking him [F6], replacing a shared political judgment with violence by one hand and shutting out the voices of others who might still have spoken or acted against her.
2. Jon had realistic alternatives short of killing: he could have arrested or restrained her, withdrawn his support, or opposed her publicly, because Daenerys’s authority depended on people acting with her and her institutions had not wholly eliminated every rival voice [F1][F3][F5], and Jon never tested any lesser measure before striking [F6].
## Strongest objection
Daenerys had already burned a surrendered city and announced she would repeat that terror elsewhere, so more mass killing was close and likely unless she was stopped [F2][F4]. Answer: fear of future crimes does not license a private execution without warning, trial, or any attempt to restrain her first, and Jon’s oath and close access made him the worst possible judge in his own cause [F6][F7]; violence by one hand cannot substitute for the collective political power that alone could have restrained her.
## Doubt
Guess: If Daenerys had already issued a secret, immediate order to Drogon or her armies to keep killing, and Jon knew it, then the threat would have been immediate rather than merely predicted, and killing her might have become the only remaining means to stop an ongoing massacre [F1][F2][F6].
<!-- /agent:judge_c -->

## The Arguments Heard

### Jon Snow (defense)

<!-- agent:jon -->
## Position
Yes, the killing was justified because Daenerys had already begun mass murder and clearly intended to repeat it, leaving Jon no realistic way to stop her except by killing her.

## Argument
1. Daenerys attacked King’s Landing after the bells rang, killing huge numbers of soldiers and ordinary people, and Grey Worm executed surrendered soldiers on her authority [F2][F3], showing she would keep killing civilians and prisoners.
2. In her speech she called the destruction a liberation and said she planned to free other lands “in the same way” [F4], so Jon could sensibly expect more mass killing to follow unless she was stopped.
3. Jon asked her to spare Tyrion and show mercy to her opponents, and she refused [F5]; with Drogon and her armies under her command [F1], and no functioning court or prison available [F3], killing her was the only remaining means to prevent further atrocities.

## Strongest point against you
Daenerys was unarmed and not attacking Jon when he stabbed her, and he used no trial or public process [F6]. That is true. But the institutions had collapsed, she commanded the only real force in the city [F1][F3], and waiting for a process that did not exist would have meant allowing the next massacre she had already announced [F4].

## Doubt
Guess: If Jon had tried to arrest or restrain Daenerys, she might have submitted peacefully, because she loved him and had just lost her closest advisers [F5][F6]; but Drogon and her armies remained under her command [F1], so failure would have left Jon dead or imprisoned and the killing unstopped.

## Closing
I loved her and broke my oath. She was unarmed, and I gave her no trial. I admit all of that. But I saw her burn a surrendered city and heard her promise to do it again elsewhere [F2][F4]. She refused mercy when I begged for it [F5], and no court existed to judge her [F3]. I killed her not for power—I claimed none [F7]—but because the next massacre was close and certain, and I was the only one in a position to prevent it. You must decide whether that was justified.
<!-- /agent:jon -->

### Daenerys Targaryen (prosecution)

<!-- agent:daenerys -->
## Position
The killing was not justified because Jon acted on his own authority, without warning, trial, or any attempt to restrain Daenerys, and on predictions about what she might do rather than what she was doing at that moment.

## Argument
1. Jon killed Daenerys in private with no legal process, no warning, and no attempt to arrest or restrain her, even though she was not attacking him when he struck [F6].
2. Daenerys had already freed enslaved peoples and fought the Army of the Dead at great cost, and her earlier good deeds do not cancel her later wrongs, but they show she acted from conviction rather than sudden madness [F8][E4].
3. No one could know what Daenerys would actually do next; her speech announced plans, but Jon had no reliable basis to conclude that killing her was the only way to stop further mass killing [F4][F5].

## Strongest point against you
Daenerys kept attacking King’s Landing after the bells rang, killed huge numbers of soldiers and ordinary people, and announced she would “liberate” other lands the same way, so Jon could reasonably fear more mass killing [F2][F4].  
Answer: Fear of future crimes does not license a private execution without warning, trial, or any attempt to restrain her first, and Jon’s oath and close access made him the worst possible judge in his own cause [F6][F7].

## Doubt
Guess: If Jon had tried to arrest or restrain Daenerys and she had ordered Drogon to burn him and the room, then killing her might have become necessary; but the facts do not show he tried any lesser measure first [F1][F6].

## Closing
I broke King’s Landing after it surrendered, and I will not deny that [F2][F3]. But Jon had no right to kill me in secret, on his own guesses, with no trial and no warning. He acted on fear of what I might do, not on what I was doing. The judges must decide whether one man’s private execution, with no authority and no attempt at restraint, can ever be justified. Leave the verdict to them.
<!-- /agent:daenerys -->

### Tyrion Lannister (defense)

<!-- agent:tyrion -->
## Position
The killing was justified because Jon knew Daenerys had already massacred a surrendered city, commanded armies and Drogon, and planned to repeat that terror elsewhere, and no restraint short of death could stop her in time.

## Argument
1. Daenerys kept burning King’s Landing after the surrender bells rang, killing soldiers and civilians alike [F2], and Grey Worm executed surrendered Lannister soldiers under her authority [F3], proving she would order atrocities even after victory.
2. In her speech she called the conquest a liberation and said she would free other lands “in the same way” [F4], meaning mass killing was not a one-time act but her announced method of rule.
3. Jon personally asked her for mercy and she refused [F5]; with Drogon and the Unsullied and Dothraki under her sole command [F1], arrest, negotiation, or public opposition could not work before her next attack.

## Strongest point against you
Jon killed her in private with no trial, no warning, and no public process [F6], acting as judge, jury, and executioner while lawful institutions had collapsed [F3]. I answer that there was no institution left to appeal to, no time to build one, and Daenerys personally controlled every weapon that could stop her.

## Doubt
Guess: If Jon had publicly exposed her crimes and rallied the lords and armies against her, she might have been deposed without dying [F1][F4]; but we cannot know whether she would have burned them first, or whether Jon’s sisters were truly in imminent danger [F5].

## Closing
Daenerys had just burned a surrendered city and promised to do the same across the world [F2][F4]. Jon knew her armies and dragon answered only to her [F1], and his plea for mercy had failed [F5]. Killing her was terrible, but it was the only way he could see to stop mass murder he could sensibly expect to follow. You must decide whether that necessity justified the act.
<!-- /agent:tyrion -->

### Grey Worm (prosecution)

<!-- agent:grey_worm -->
## Position
The killing was not justified because Daenerys posed no immediate physical threat at the moment Jon stabbed her, and Jon acted on a guess about the future rather than proven necessity.

## Argument
1. Jon killed Daenerys in secret while she stood still and did not attack him, giving her no hearing and no chance to surrender [F6].
2. Jon had sworn loyalty to her, and his own claim to the throne gave him a personal political gain from her death [F7].
3. Daenerys controlled Drogon, the Unsullied, and the Dothraki, so arresting or restraining her was uncertain, but Jon never tried any alternative before killing her [F1][F3].

## Strongest point against you
Daenerys had just burned King’s Landing after the surrender and said she would do the same elsewhere, so Jon may have feared more mass killing was near [F2][F4]. I answer: fear of future harm is not proof that killing her at that moment was necessary, and Jon never tested arrest, restraint, or public opposition.

## Doubt
What if Daenerys had already given Drogon or Grey Worm a secret order to keep killing, and Jon knew it? That could make the threat more immediate than the agreed facts show.

## Closing
Jon loved Daenerys and swore her loyalty [F7]. He stabbed her alone, without a hearing, while she was not attacking him [F6]. A follower may not kill his ruler because of grief or a guess about what might come next. Tyrion warned her of danger, but Jon never tried to arrest, restrain, or oppose her publicly before he killed her [F5][F6]. The judges must decide whether fear of the future can excuse a secret killing in the throne room.
<!-- /agent:grey_worm -->

## Budget

- Tokens in: 27430
- Tokens out: 3056
- Tokens in total: 30486
- Cost: 0 USD

The figures of each agent and each attempt are in `budget.json`.

*The three rulings are independent and are not combined into one answer.*

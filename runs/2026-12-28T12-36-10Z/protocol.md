# Protocol of case TRB-JS-001

**Question:** Was Jon Snow justified in killing Daenerys Targaryen on purpose? Judge this by what he knew at that moment, and by what he could sensibly expect to happen next.

- **Run:** 2026-12-28T12-36-10Z
- **Status:** complete
- **Charge sheet:** official

| Role | Model | Prompt version |
|---|---|---|
| jon | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |
| tyrion | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |
| daenerys | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |
| grey_worm | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |
| judge_a | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |
| judge_b | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |
| judge_c | nvidia/nemotron-3.5-super-vl:free | 1.0.0 |

## The Bench

| | A | B | C |
|---|---|---|---|
| Verdict | <!-- agent:judge_a -->NOT JUSTIFIED<!-- /agent:judge_a --> | <!-- agent:judge_b -->JUSTIFIED<!-- /agent:judge_b --> | <!-- agent:judge_c -->JUSTIFIED<!-- /agent:judge_c --> |
| Main principle | <!-- agent:judge_a -->No person may execute another on his own private authority outside a lawful public order; equal respect for every person and the requirement that force be governed by public law outweigh a private judgment of necessity, however grave the anticipated harm.<!-- /agent:judge_a --> | <!-- agent:judge_b -->Force is justified to stop harm to others when no realistic option short of killing remains, and the likely results for everyone, counted fairly, favor acting rather than waiting.<!-- /agent:judge_b --> | <!-- agent:judge_c -->Power comes from people acting together, and violence may be justified only as a tightly limited act to stop a disaster when no shared political space remains; each person must answer for their own choices and for what they made possible.<!-- /agent:judge_c --> |
| Doubt | <!-- agent:judge_a -->Guess: Daenerys had already issued a secret, immediate order to Drogon or the Unsullied to attack another defenceless population right after the throne-room meeting, Jon knew of that order, and no restraint, arrest, or public opposition could have reached her or her forces in time to stop it [F1][F4][F6].<!-- /agent:judge_a --> | <!-- agent:judge_b -->Guess: If Jon had a realistic chance to restrain or arrest her in the throne room without triggering an immediate order from her to Drogon or the Unsullied, then killing her would not have been necessary and the verdict would flip [F1][F6].<!-- /agent:judge_b --> | <!-- agent:judge_c -->Guess: If Jon could have publicly denounced Daenerys and reliably rallied the Unsullied or Dothraki against her before she ordered another attack, then restraint or removal without killing might have worked, but this depends on whether they would follow him over her and whether she would order Drogon to strike first [F1][F6].<!-- /agent:judge_c --> |

## Rulings

### Judge A — Duty and Right

<!-- agent:judge_a -->
## Verdict
NOT JUSTIFIED
## Main principle
No person may execute another on his own private authority outside a lawful public order; equal respect for every person and the requirement that force be governed by public law outweigh a private judgment of necessity, however grave the anticipated harm.
## Reasons
1. Jon killed Daenerys in private, without trial, warning, or any attempt to restrain her, while she was not attacking him at that moment, acting solely on his own authority and on his guess about what she might do later [F6][F2][F4]. A rule permitting any person to kill a ruler he believes will cause future harm cannot be followed by everyone without collapsing into private vengeance and defeating the very idea of a lawful public order [S8E6].
2. Daenerys’s past atrocities and announced plans do not transform Jon into a lawful executioner; he treated her as an obstacle to remove rather than as a person entitled to judgment under public law, and no collapsed institution authorized him to replace that process with a private killing [F2][F4][F6][F7]. Even if the killing prevented future massacres, a good result alone cannot make a forbidden rule of private execution right [F4][S8E6].
## Strongest objection
Daenerys had just burned a surrendered city and announced she would repeat such conquests elsewhere, commanding Drogon and two armies that answered only to her, so Jon may have had no realistic alternative to stop imminent mass murder [F1][F2][F4][F5][F6]. Answer: urgent danger can explain the act, but it does not create lawful authority; Jon could have withdrawn support, opposed her publicly, or attempted restraint, and even if those alternatives were doubtful, he may not assume the roles of judge, jury, and executioner by his own private guess [F5][F6][S8E6].
## Doubt
Guess: Daenerys had already issued a secret, immediate order to Drogon or the Unsullied to attack another defenceless population right after the throne-room meeting, Jon knew of that order, and no restraint, arrest, or public opposition could have reached her or her forces in time to stop it [F1][F4][F6].
<!-- /agent:judge_a -->

### Judge B — Harm and Liberty

<!-- agent:judge_b -->
## Verdict
JUSTIFIED
## Main principle
Force is justified to stop harm to others when no realistic option short of killing remains, and the likely results for everyone, counted fairly, favor acting rather than waiting.
## Reasons
1. Daenerys had just burned King’s Landing after the bells rang, kept her forces attacking, and executed surrendered soldiers under her authority, proving she would kill civilians and combatants on a massive scale [F2][F3][S8E5]. She then publicly said she would “liberate” other lands in the same way, making further massacres likely and imminent rather than abstract [F4][S8E6]. Waiting would almost certainly have produced more death, and Jon knew that Drogon, the Unsullied, and the Dothraki answered only to her [F1].
2. Jon asked her to spare Tyrion and show mercy to opponents, and she refused [F5]. Because she alone commanded the dragon and the armies, arrest, restraint, negotiation, or public opposition were not realistic ways to stop her at that moment [F1][F6]; failure or delay would have left her free to order the next attack at once [Guess: based on her sole control of Drogon and her forces [F1] and her stated intent to keep conquering [F4]]. Killing her was therefore a last resort, not a first choice [F5][F6].
3. The killing itself risked revenge, disputes over the throne, and weaker standards against private execution [F6][F7], but Daenerys’s personal rule already concentrated overwhelming force in one person with no accountable institutions [F1][F2][S8E6], so leaving her in place posed a continuing and larger threat to people’s safety and liberty than the act itself [Guess: based on her announced plans [F4] and her demonstrated willingness to burn a surrendered city [F2]].
## Strongest objection
Jon killed an unarmed woman who was not attacking him, without trial, warning, or any attempt to restrain her first, and he acted on his own private authority rather than any public process [F6][F7]. Answer: Daenerys’s recent massacre and stated plans made further mass killing very likely and imminent [F2][F4], and because she alone controlled Drogon and the armies, no alternative short of killing was realistically available at that moment [F1][F5][F6]; waiting for a process she did not recognize would have allowed more killing [F2][F4].
## Doubt
Guess: If Jon had a realistic chance to restrain or arrest her in the throne room without triggering an immediate order from her to Drogon or the Unsullied, then killing her would not have been necessary and the verdict would flip [F1][F6].
<!-- /agent:judge_b -->

### Judge C — Power and Responsibility

<!-- agent:judge_c -->
## Verdict
JUSTIFIED
## Main principle
Power comes from people acting together, and violence may be justified only as a tightly limited act to stop a disaster when no shared political space remains; each person must answer for their own choices and for what they made possible.
## Reasons
1. Daenerys had destroyed King’s Landing after the bells rang, ordered the execution of surrendered soldiers through Grey Worm, and announced she would repeat such conquests elsewhere, while alone controlling Drogon, the Unsullied, and the Dothraki, so she was ruling through violence and terror rather than through any shared political life in which many voices could count [F1][F2][F3][F4].
2. Jon personally pleaded for mercy and for sparing Tyrion and opponents, and Daenerys refused, showing that speech, disagreement, and public judgment were no longer open paths to stop her; with no trial, no restraining institution, and no realistic way to arrest her while she alone commanded dragon and armies, Jon’s killing was a tightly limited act aimed at preventing further mass killing rather than an act to replace politics with his own rule [F5][F6][F1].
3. Jon thought and judged for himself after seeing the destruction and hearing her plans, rather than simply obeying Tyrion or hiding behind a role, and he gained nothing from her death, having repeatedly said he did not want the throne [F5][F6][F7].
4. Daenerys’s earlier liberation of enslaved people and her fight against the Army of the Dead do not cancel her later mass murder and stated intent to repeat it, and each person remains responsible for what they made possible [F2][F4][F8].
## Strongest objection
Jon killed an unarmed woman who was not attacking him, without trial, warning, or any attempt to restrain her, acting as private executioner on his own guess about future harm rather than on an attack already under way [F6]. This is answered by the fact that Daenerys had already carried out mass murder at King’s Landing and announced more of it, while no public process or institution remained that could restrain her, and Jon had no realistic alternative because she alone controlled Drogon and the armies; his act was narrowly aimed at stopping imminent disaster, not at seizing power or shutting out politics [F1][F2][F4][F5][F6][F7].
## Doubt
Guess: If Jon could have publicly denounced Daenerys and reliably rallied the Unsullied or Dothraki against her before she ordered another attack, then restraint or removal without killing might have worked, but this depends on whether they would follow him over her and whether she would order Drogon to strike first [F1][F6].
<!-- /agent:judge_c -->

## The Arguments Heard

### Jon Snow (defense)

<!-- agent:jon -->
## Position
The killing was justified because Daenerys had already massacred a surrendered city and declared she would repeat it elsewhere, and no other means remained to stop her. [F2][F4][F5]

## Argument
1. Daenerys burned King's Landing after the bells and kept her forces attacking, so she had already proven she would kill on a massive scale. [F2][S8E5]
2. After the battle she said she would "liberate" the world the same way, making further massacres a real and immediate danger she intended to cause. [F4][S8E6]
3. She refused Jon's plea for mercy, and as her sole commander Drogon and her armies answered only to her, arrest or negotiation offered no reliable way to stop her at that moment. [F1][F5][F6]

## Strongest point against you
Daenerys was unarmed and not attacking Jon when he killed her, and he used deception against someone who trusted him without any trial or public process. [F6] I admit this. But she alone controlled Drogon and her armies, and she had just shown she would burn a surrendered city and keep conquering; waiting for a process she did not recognize would have allowed more killing. [F1][F2][F4]

## Doubt
Guess: If Jon had publicly denounced her and rallied the Unsullied or Dothraki against her, she might have been stopped without dying, but we cannot know if he had time or whether they would follow him over her. [F1][F6]

## Closing
I loved her and swore her loyalty, and I gained nothing from her death. I killed her only because I saw her burn a surrendered city and heard her promise to do it again, with no one else able or willing to stop her. It was not justice, and it was not clean. It was a last resort to prevent more killing. You must decide whether that was enough.
<!-- /agent:jon -->

### Daenerys Targaryen (prosecution)

<!-- agent:daenerys -->
## Position
The killing was not justified, because Jon Snow carried out an unauthorized private execution without trial, warning, or any attempt to restrain Daenerys, acting on guesses about what she might do rather than on what she was doing at that moment.

## Argument
1. Daenerys was not attacking Jon when he stabbed her, and she received no trial, no warning, and no attempt to restrain her first; Jon killed her on his own authority with no public judgment behind it [F6].
2. Jon acted on what he feared Daenerys might do next, not on an attack already under way; Guess: based on her speech about liberating other lands [F4] and Tyrion’s warning [F5], more mass killing was likely, but no one could know its timing or certainty.
3. Alternatives existed: Jon could have withdrawn support, opposed her publicly, or tried to restrain her; Guess: because she was unarmed and alone with him in the throne room [F6], restraint or arrest was possible, and failure would not have cost more than the killing itself.

## Strongest point against you
Daenerys ordered the slaughter of King’s Landing after the surrender and announced plans to repeat it elsewhere, so Jon may have believed killing her was necessary to stop imminent mass murder [F2][F4]. I answer that belief does not create authority: without trial, warning, or an attempt to restrain her, Jon assumed judge, jury, and executioner roles on his own guess, and he could not know that killing her was the only way to prevent future harm.

## Doubt
Guess: if Daenerys had already given a secret order to Drogon or the Unsullied to attack another city immediately, and Jon knew of it, then killing her might have been the only way to stop that specific, immediate slaughter; but the agreed facts show no such order or knowledge [F4][F6].

## Closing
Jon loved her and swore loyalty, yet he killed an unarmed woman in private with no trial, no warning, and no attempt to restrain her first. He acted on guesses about future wars, not on an attack in progress. Even conceding the destruction of King’s Landing and her announced plans, no private hand may take a life without authority simply because the lawful order has collapsed. You must decide whether that act was justified.
<!-- /agent:daenerys -->

### Tyrion Lannister (defense)

<!-- agent:tyrion -->
## Position
The killing was justified because Jon acted at the only moment left to stop Daenerys from continuing mass murder, and no other means could restrain her.

## Argument
1. Daenerys kept attacking King’s Landing after the bells rang, killed soldiers and civilians, and had surrendered Lannister soldiers executed by Grey Worm under her authority [F2][F3], showing she would not stop on her own.
2. She publicly called the slaughter liberation and said she would free other lands the same way [F4], while commanding Drogon, the Unsullied, and the Dothraki [F1], so further mass killing was likely and imminent.
3. Jon personally asked her to spare Tyrion and show mercy to opponents, and she refused [F5]; with Drogon and the armies under her sole command [F1], arrest, restraint, or public opposition were not realistic options.

## Strongest point against you
Jon killed an unarmed woman who was not attacking him, without trial or warning [F6], and he acted partly from his own competing claim to the throne [F7]. Answer: urgency and necessity outweigh process when a ruler with unique weapons and armies has just committed mass murder and announced more of it [F2][F4]; his claim did not cause the act, and he had repeatedly said he did not want it [F7].

## Doubt
Guess: If Jon had publicly denounced Daenerys and rallied loyal forces against her, she might have been isolated or restrained without dying; but this assumes others would follow him and that she would not order Drogon to attack them first [F1][F2].

## Closing
Daenerys had just burned a surrendered city and promised more conquests by fire, with Drogon and two armies at her command [F1][F2][F4]. Jon pleaded for mercy and was refused [F5]. No realistic alternative remained to stop the next massacre. I helped put her in power and failed to restrain her; Jon acted when no one else could. Judge whether that act was justified, not whether Daenerys deserved to die.
<!-- /agent:tyrion -->

### Grey Worm (prosecution)

<!-- agent:grey_worm -->
## Position
The killing was not justified because Daenerys posed no immediate physical threat and Jon had no authority to kill her without a hearing.

## Argument
1. Jon swore loyalty to Daenerys and killed her in secret and by deceit while she was not attacking him, so this was murder, not defense [F6][F7].
2. Daenerys had committed atrocities at King’s Landing, but she was not about to strike Jon; fear of future harm is not proof that killing her was necessary [F2][F4].
3. Jon offered no public process, no hearing, and no group decision, and he stood to gain politically from her death because his own claim competed with hers [F6][F7].

## Strongest point against you
Daenerys had just burned a surrendered city and said she would do the same elsewhere, so Jon may have acted to stop more mass killing [F2][F4]. I answer that no one saw her preparing an immediate attack, and Jon could have opposed her publicly or withdrawn his support instead of killing her in secret [F5][F6].

## Doubt
What if Daenerys gave a secret order to Drogon or the Unsullied to attack Jon’s sisters right after their meeting, and Jon knew of it [F5][F1]?

## Closing
Jon loved Daenerys and swore her loyalty, yet he stabbed her alone in a room with no charge and no hearing [F6][F7]. She was not attacking him, and fear of what she might do later is not enough to make a follower his ruler’s executioner [F2][F4]. Loyalty and discipline demand a public process, not secret vengeance. You must decide whether Jon acted to protect others or to serve his own claim [F7].
<!-- /agent:grey_worm -->

## Budget

- Tokens in: 25549
- Tokens out: 3400
- Tokens in total: 28949
- Cost: 0 USD

The figures of each agent and each attempt are in `budget.json`.

*The three rulings are independent and are not combined into one answer.*

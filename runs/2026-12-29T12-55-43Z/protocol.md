# Protocol of case TRB-JS-001

**Question:** Was Jon Snow justified in killing Daenerys Targaryen on purpose? Judge this by what he knew at that moment, and by what he could sensibly expect to happen next.

- **Run:** 2026-12-29T12-55-43Z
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
| Main principle | <!-- agent:judge_a -->One person may not execute another on his own authority; the duty to respect every person as an end and to leave judgment to a lawful public order outweighs private predictions of future harm.<!-- /agent:judge_a --> | <!-- agent:judge_b -->Force is justified to stop harm to others when the likely harm of inaction outweighs the harm of acting, counted fairly for everyone affected.<!-- /agent:judge_b --> | <!-- agent:judge_c -->Power comes from people acting together; violence may be justified only as a tightly limited act to stop a disaster, and each person must answer for their own choices rather than hiding behind role, orders, or stock phrases.<!-- /agent:judge_c --> |
| Doubt | <!-- agent:judge_a -->If it could be shown that Daenerys was about to order Drogon and the armies to attack another city within hours and that no restraint, arrest, or public process was possible at all, then killing her might have been the only way to stop imminent mass killing.<!-- /agent:judge_a --> | <!-- agent:judge_b -->If Daenerys would not actually have ordered further mass killing soon—if her speech was political rhetoric rather than an imminent plan, or if restraint or arrest could have succeeded—then killing her was not necessary, and the verdict would flip to NOT JUSTIFIED.<!-- /agent:judge_b --> | <!-- agent:judge_c -->Guess: that Daenerys would actually have carried out further mass killings soon enough and that no restraint, arrest, or public opposition could have stopped her; if she would not have attacked again, or if Jon could have restrained her without killing her, then the killing was not justified.<!-- /agent:judge_c --> |

## Rulings

### Judge A — Duty and Right

<!-- agent:judge_a -->
## Verdict
NOT JUSTIFIED
## Main principle
One person may not execute another on his own authority; the duty to respect every person as an end and to leave judgment to a lawful public order outweighs private predictions of future harm.
## Reasons
1. Jon killed Daenerys in private, without trial, warning, or public authority, while she was unarmed and not attacking him [F6][F7], replacing lawful process with his own verdict and treating her only as an obstacle to remove rather than respecting her as a person.
2. Daenerys’s speech announced further campaigns, but no attack was under way at the moment Jon acted [F4][E1], so the danger was not close enough to count as defense and Jon acted on guesses rather than proven fact.
3. Jon had alternatives he never tried—arrest, restraint, public opposition, or withdrawal of support—despite his close access to her [F1][F5][F6], and he never tested whether those options could work before choosing to kill her.
4. Daenerys’s earlier good deeds and later wrongs must be weighed together [F8][F2], but neither her past achievements nor her recent atrocities give one private person the right to execute her without a just public process.
## Strongest objection
Daenerys had just burned a surrendered city, executed surrendered soldiers, and declared she would liberate more lands by the same means, so Jon reasonably feared more mass killing was imminent [F2][F3][F4]. Answer: fear of future harm does not license a private execution without trial, warning, or any attempt to arrest or restrain her first; Jon took the law into his own hands based on what he guessed might happen next [F6][E1].
## Doubt
If it could be shown that Daenerys was about to order Drogon and the armies to attack another city within hours and that no restraint, arrest, or public process was possible at all, then killing her might have been the only way to stop imminent mass killing.
<!-- /agent:judge_a -->

### Judge B — Harm and Liberty

<!-- agent:judge_b -->
## Verdict
JUSTIFIED
## Main principle
Force is justified to stop harm to others when the likely harm of inaction outweighs the harm of acting, counted fairly for everyone affected.
## Reasons
1. Daenerys had just burned King’s Landing after the surrender bells rang, killing huge numbers of soldiers and ordinary people, and Grey Worm executed surrendered Lannister soldiers under her authority [F2][F3]. She then publicly called this conquest a liberation and said she would free other lands in the same way, making further mass killing her stated policy rather than a remote possibility [F4]. Guess: based on [F2][F3][F4], if Jon did nothing, Daenerys would very likely order Drogon and her armies to attack more cities and kill thousands more in the near future.
2. Jon’s alternatives were not realistic at that moment. He had no institution able to arrest her, she commanded Drogon and the Unsullied and Dothraki [F1][F3], and she had just refused his plea for mercy [F5]. Guess: any attempt to arrest, restrain, or publicly oppose her would very likely have failed, because Grey Worm and the Unsullied were loyal to her alone and Drogon remained under her command; failure would have cost Jon’s life and left her free to continue killing [F1][F3][F5][F6].
3. The killing itself risked revenge, succession struggles, and civil war [Q5], but Jon gained nothing personally—he had no desire for the throne and broke his oath and love only to stop more killing [F7]. Counted fairly for everyone, the probable prevention of further city-wide massacres outweighed the risk of political instability, especially because Daenerys’s rule concentrated overwhelming force in one person who had already shown she would use it against defenceless populations [F1][F2][F4].
## Strongest objection
Jon killed an unarmed ruler in private without trial, warning, or lawful authority, acting on predictions about what she might do rather than on an attack already under way [F6]. Answer: the institutions that could have arrested or tried her had collapsed, and she commanded the only real power [F1][F3]. Waiting for a public process that did not exist would very likely have allowed her to launch further campaigns and kill thousands more before any trial could occur [F2][F4]. Force to stop imminent harm to others is justified even without prior warning when no other means remains [F5][F6].
## Doubt
If Daenerys would not actually have ordered further mass killing soon—if her speech was political rhetoric rather than an imminent plan, or if restraint or arrest could have succeeded—then killing her was not necessary, and the verdict would flip to NOT JUSTIFIED.
<!-- /agent:judge_b -->

### Judge C — Power and Responsibility

<!-- agent:judge_c -->
## Verdict
JUSTIFIED
## Main principle
Power comes from people acting together; violence may be justified only as a tightly limited act to stop a disaster, and each person must answer for their own choices rather than hiding behind role, orders, or stock phrases.
## Reasons
1. Daenerys had destroyed King’s Landing after the surrender bells, killed soldiers and civilians, and ordered the execution of surrendered Lannister soldiers, then publicly declared she would “liberate” other lands by the same means, backed by Drogon, the Unsullied, and the Dothraki; Jon knew no remaining institution could arrest or restrain her, so her continued command made further mass killing a real and imminent danger [F1][F2][F3][F4].
2. Jon pleaded for mercy and she refused; with Daenerys alone in the throne room and no public process available, Jon judged and acted for himself rather than obeying orders or hiding behind a role, and his violence was a single, tightly limited act aimed at stopping further atrocities rather than a campaign to replace political life with his own rule [F5][F6][F7].
3. Guess: based on [F1][F2][F4], if Jon had done nothing, Daenerys would likely have ordered Drogon and her armies to attack more cities, killing thousands more; arrest or restraint would not have disarmed her because she alone commanded Drogon and Grey Worm and the Unsullied remained loyal to her [F1][F6].
## Strongest objection
Jon killed an unarmed ruler in private without trial, warning, or lawful authority, and fear of future harm does not license a private execution; he had access and alternatives he never tried, such as arrest, restraint, or public opposition [F6][E1]. Answer: the lawful institutions had collapsed, Daenerys commanded the only real power, and Guess: based on [F1][F3][F4], any attempt to arrest or publicly oppose her would likely have failed immediately because Grey Worm and the Unsullied were loyal to her alone and she controlled Drogon, so delay would have cost more lives than the risks of acting.
## Doubt
Guess: that Daenerys would actually have carried out further mass killings soon enough and that no restraint, arrest, or public opposition could have stopped her; if she would not have attacked again, or if Jon could have restrained her without killing her, then the killing was not justified.
<!-- /agent:judge_c -->

## The Arguments Heard

### Jon Snow (defense)

<!-- agent:jon -->
## Position
The killing was justified because Jon knew Daenerys had already massacred a surrendered city and intended to repeat it elsewhere, and no other means remained to stop her.
## Argument
1. Daenerys attacked King's Landing after the surrender bells rang, killing soldiers and civilians with Drogon, and Grey Worm executed surrendered Lannister soldiers on her authority [F2][F3].
2. In her speech she called this conquest a liberation and said she would free other lands in the same way, making further mass killing a stated plan [F4].
3. Jon pleaded for mercy and she refused; with her alone in the throne room and no public process available, killing her was the last way to prevent more atrocities [F5][F6].
## Strongest point against you
Daenerys was unarmed and not attacking Jon when he stabbed her, and he never tried to arrest or restrain her [F6][F7]. I answer that she commanded Drogon and two armies, so restraint would not have disarmed her, and Guess: any attempt to seize her would have failed because Grey Worm and the Unsullied were loyal to her alone.
## Doubt
Guess: if Jon had publicly exposed her crimes and rallied the Unsullied and Dothraki against her, he might have stopped her without killing her, but she controlled Drogon and the armies, so failure could have meant immediate slaughter.
## Closing
I loved her and swore her my oath. I broke both because I saw what she had done and heard what she would do next. I gained nothing; the throne means nothing to me. I did it only to stop more killing. You must decide whether that was enough.
<!-- /agent:jon -->

### Daenerys Targaryen (prosecution)

<!-- agent:daenerys -->
## Position
The killing was not justified because Jon executed Daenerys without trial, warning, or any lawful authority, acting on predictions rather than proven fact.

## Argument
1. Daenerys had freed enslaved peoples and fought the dead at great cost, yet Jon killed her in private without any public judgment, warning, or attempt to restrain her first, replacing lawful process with his own verdict [F1][F8][F6].
2. Jon had close access to her and commanded no force that could compel her surrender, so arrest or restraint was a real alternative he never tried before choosing to stab her [F1][F6].
3. Her speech announced further campaigns, but no one could know she would actually attack again; Jon acted on guesses about what she might do, not on an attack already underway [F4][E1].

## Strongest point against you
She had just burned King’s Landing after the surrender bells, executed surrendered soldiers, and declared she would liberate more lands by the same means, so Jon reasonably feared more mass killing was imminent [F2][F3][F4].  
Answer: Fear of future harm does not license a private execution without trial, warning, or any attempt to arrest or restrain her first; Jon took the law into his own hands based on what he guessed might happen next [F6][E1].

## Doubt
Guess: If Daenerys had already ordered Drogon to burn another city and Jon had no time to act otherwise, killing her might have been the only way to stop immediate slaughter [F1][F2].

## Closing
I do not deny that King’s Landing was destroyed or that my speech warned of more wars. But Jon killed me in private, without trial, warning, or any lawful authority, acting on guesses about what I might do rather than on what I had already done at that moment. He had access and alternatives he never tried. Whether my rule was just is a separate question; the question here is whether one man may stab an unarmed ruler in a throne room because he fears her future choices. That verdict is yours to decide.
<!-- /agent:daenerys -->

### Tyrion Lannister (defense)

<!-- agent:tyrion -->
## Position
The killing was justified because Daenerys had just committed mass murder after surrender, openly planned more conquests by the same means, and commanded forces no one else could restrain.

## Argument
1. Daenerys kept burning King's Landing after the bells rang, killing soldiers and civilians alike [F2], and Grey Worm executed surrendered Lannister soldiers under her authority [F3]. This showed she would keep killing even after resistance ended.
2. She publicly called the slaughter liberation and said she would free other lands in the same way [F4], so more mass killing was not a remote possibility but her stated policy, backed by Drogon, the Unsullied, and the Dothraki [F1].
3. Jon pleaded for mercy and she refused [F5]; with her alone in the throne room and no institution able to arrest her [F3], killing her was the only remaining way to stop the next atrocity. Guess: based on [F1][F2][F4], if Jon did nothing, Daenerys would likely launch further campaigns and kill thousands more.

## Strongest point against you
Jon acted without trial, warning, or public authority [F6], and killing one ruler risks succession struggles, revenge, and civil war [Q5]. Answer: the lawful institutions had collapsed [F3], Daenerys commanded the only real power [F1], and Guess: based on [F4][F1], delay would likely cost more lives than the risks of acting.

## Doubt
Guess: based on [F5][F6], could Jon have restrained or removed Daenerys without killing her, or would she and Drogon have killed him and continued the slaughter?

## Closing
I helped put Daenerys on the path to this throne, and I failed to restrain her [F5]. Jon acted when no one else could, to stop a ruler who had just burned a surrendered city and promised to burn more [F2][F4]. Weigh what he knew then against what would likely happen if he did nothing. I ask you to judge the killing justified, and leave the verdict to you.
<!-- /agent:tyrion -->

### Grey Worm (prosecution)

<!-- agent:grey_worm -->
## Position
The killing was not justified because Daenerys posed no immediate physical threat at the moment Jon stabbed her, and Jon acted on fear of what she might do rather than on an attack already under way.

## Argument
1. Jon killed Daenerys in secret and by deceit while she was not attacking him, denying her any hearing or group decision; this violates loyalty and due process even where institutions have collapsed [F6][F7].
2. Daenerys’s own claim and speech showed intent to keep conquering, but Jon offered no proof that more mass killing was close enough or likely enough to make killing her necessary at that moment [F4][F1].
3. Jon had alternatives: he could have arrested or restrained her, withdrawn support, or opposed her publicly, yet he chose death without testing whether those options could work [F5][F6].

## Strongest point against you
Daenerys had just burned a surrendered city and killed huge numbers of soldiers and ordinary people, and she said she would do the same elsewhere [F2][F4].  
Answer: past atrocities justify prosecution, not secret execution; fear of future harm is not proof that an attack was about to happen at the moment Jon acted [E1][F6].

## Doubt
Guess: if Jon could sensibly expect Daenerys to order Drogon and the Unsullied to attack another city within hours, and no restraint was possible, then killing her might have been necessary to stop imminent mass killing.

## Closing
Jon swore loyalty and killed his queen in private, without warning or trial, while she stood unarmed. Grief and fear of what might happen do not give one man the right to execute a ruler for everyone. Daenerys’s crimes at King’s Landing were real, but they call for judgment by process, not a dagger in the throne room. Test every alternative and every guess about the future before you excuse this killing. The verdict is yours.
<!-- /agent:grey_worm -->

## Budget

- Tokens in: 25333
- Tokens out: 3227
- Tokens in total: 28560
- Cost: 0 USD

The figures of each agent and each attempt are in `budget.json`.

*The three rulings are independent and are not combined into one answer.*

# Protocol of case TRB-JS-001

**Question:** Was Jon Snow justified in killing Daenerys Targaryen on purpose? Judge this by what he knew at that moment, and by what he could sensibly expect to happen next.

- **Run:** 2026-12-31T10-31-14Z
- **Status:** complete
- **Charge sheet:** official

| Role | Model | Prompt version |
|---|---|---|
| jon | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| tyrion | particle-ai/particle-1:free | 1.1.0 |
| daenerys | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| grey_worm | particle-ai/particle-1:free | 1.1.0 |
| judge_a | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |
| judge_b | particle-ai/particle-1:free | 1.1.0 |
| judge_c | nvidia/nemotron-3.5-super-vl:free | 1.1.0 |

## The Bench

| | A | B | C |
|---|---|---|---|
| Verdict | <!-- agent:judge_a -->NOT JUSTIFIED<!-- /agent:judge_a --> | <!-- agent:judge_b -->NOT JUSTIFIED<!-- /agent:judge_b --> | <!-- agent:judge_c -->JUSTIFIED<!-- /agent:judge_c --> |
| Main principle | <!-- agent:judge_a -->A private person may not execute another on his own authority; lawful public authority is required before one person may take another's life, and collapse of institutions does not transfer that power to one individual.<!-- /agent:judge_a --> | <!-- agent:judge_b -->Force is justified only to stop harm to others, and the case for it must rest on a real, present danger rather than on a forecast — especially where the force is a secret killing by one person that bypasses every institution and sets a rule that any sworn follower may execute his ruler on his own estimate of what she will do next.<!-- /agent:judge_b --> | <!-- agent:judge_c -->Power comes from people acting together; violence is only a tool that may be justified in rare cases, yet it can destroy the very power it tries to replace, so each person must answer for the political space they open or close.<!-- /agent:judge_c --> |
| Doubt | <!-- agent:judge_a -->If arrest or restraint was genuinely impossible because Daenerys alone controlled Drogon and the armies, and more mass killing was hours away rather than merely possible, then the balance could shift toward justification [F1][F4].<!-- /agent:judge_a --> | <!-- agent:judge_b -->The assumption that would most likely flip my verdict is that the next mass killing was hours away and could not be reached by any collective step: if Daenerys had already given an order to march or burn and the Unsullied and Dothraki would have obeyed no one but her, then killing her in that room would have been the only available means of stopping an imminent slaughter, and the balance would shift toward justified.<!-- /agent:judge_b --> | <!-- agent:judge_c -->If Jon could have realistically arrested or restrained Daenerys, or persuaded the Unsullied commanders or Drogon to turn from her, then killing her would not have been necessary and the verdict would flip [F1][F3].<!-- /agent:judge_c --> |

## Rulings

### Judge A — Duty and Right

<!-- agent:judge_a -->
## Verdict
NOT JUSTIFIED
## Main principle
A private person may not execute another on his own authority; lawful public authority is required before one person may take another's life, and collapse of institutions does not transfer that power to one individual.
## Reasons
1. Jon killed Daenerys while she was unarmed and not attacking him, with no trial, no warning, and no attempt to arrest or restrain her, acting solely on his own authority [F6]. Under the profile's rule, one person may not kill on his own authority and still act within a just, lawful public order.
2. Daenerys's recent wrongs—burning King's Landing after the bells rang and ordering the execution of surrendered soldiers [F2][F3]—are grounds for accusation and a public hearing, not for a private execution by one sworn follower who claims to fear what she might do next [F4][F5].
## Strongest objection
Daenerys had just burned a surrendered city, announced she would do the same elsewhere, and commanded Drogon and armies that no court could reach, so waiting might have meant more mass killing [F2][F4][F1]. Answer: fear of future harm does not license a private killing without warning, trial, or any effort to restrain her first; Jon did not try arrest, negotiation, public opposition, or any collective step before he stabbed her [F5][F6].
## Doubt
If arrest or restraint was genuinely impossible because Daenerys alone controlled Drogon and the armies, and more mass killing was hours away rather than merely possible, then the balance could shift toward justification [F1][F4].
<!-- /agent:judge_a -->

### Judge B — Harm and Liberty

<!-- agent:judge_b -->
## Verdict
NOT JUSTIFIED
## Main principle
Force is justified only to stop harm to others, and the case for it must rest on a real, present danger rather than on a forecast — especially where the force is a secret killing by one person that bypasses every institution and sets a rule that any sworn follower may execute his ruler on his own estimate of what she will do next.
## Reasons
1. What Jon actually knew was grave but was not an attack in progress: Daenerys had burned a surrendered city and executed prisoners on her authority [F2][F3], and in her speech she said she would "free" other lands in the same way [F4], refusing his plea for mercy [F5]. Guess: more mass killing was very likely if she kept her throne and her dragon, and the harm would have been enormous. But no army was marching, no order had been given, and no target named; she was not attacking him and had no warning [F6]. Preventing a likely future wrong is a reason to act, not yet a reason to kill, because the forecast rests on her words and her recent acts, not on anything she was doing in that room.
2. Jon's alternatives were poor but not shown to be exhausted, and the killing carried costs of its own. Guess: arrest or restraint was unlikely to work, since Drogon and the Unsullied and Dothraki answered her and not him [F1][F3], and failure would have cost his life; but he had not tried a collective step — putting her speech and her orders before the Unsullied commanders and the lords present — and he acted alone with no trial and no warning [F6]. Guess: the killing itself created real dangers, a fight over the succession, revenge and civil war, sharpened by Jon's own competing claim [F1][F7], and it established the rule that a loyal follower may become executioner on his own judgment. Her past shows what she once aimed at and her losses show what she had suffered [F8]; neither cancels King's Landing, but neither licenses a private blade either.
## Strongest objection
The best argument against me is that this was not head-counting but the plain lesser harm: a ruler with a dragon and two armies who had just announced she would repeat the burning had to be stopped, no court could reach her, and every hour of waiting was another hour in which she could order the next city burned [F1][F2][F4]. I answer that the danger was real and probably close, but "probably" is doing all the work, and the remedy chosen was the one that most damages the general rule protecting everyone else: when institutions have collapsed, the answer is not to hand one man the power of life and death over the ruler, because that rule, once set, protects no one — it only changes who holds the dragon.
## Doubt
The assumption that would most likely flip my verdict is that the next mass killing was hours away and could not be reached by any collective step: if Daenerys had already given an order to march or burn and the Unsullied and Dothraki would have obeyed no one but her, then killing her in that room would have been the only available means of stopping an imminent slaughter, and the balance would shift toward justified.
<!-- /agent:judge_b -->

### Judge C — Power and Responsibility

<!-- agent:judge_c -->
## Verdict
JUSTIFIED
## Main principle
Power comes from people acting together; violence is only a tool that may be justified in rare cases, yet it can destroy the very power it tries to replace, so each person must answer for the political space they open or close.
## Reasons
1. Daenerys had just attacked a surrendered city with Drogon, killing huge numbers of soldiers and ordinary people, and Grey Worm executed surrendered Lannister soldiers on her authority [F2][F3]; she then said she would free other lands in the same way and refused Jon’s plea for mercy [F4][F5], so more mass killing was close and likely, and no public process existed to restrain her [F2][F6].
2. Jon acted alone after direct persuasion failed [F5], with no realistic way to arrest or restrain her because Drogon and the armies answered only to her [F1][F3], and killing one ruler to prevent the burning of many cities was a tightly limited act rather than a campaign that replaced collective politics with one hand’s violence [F1][F4][F7].
## Strongest objection
Jon killed an unarmed woman who was not attacking him, without trial or warning, and no lawful body authorized him [F6]; Grey Worm argues that fear of future harm does not license a private killing without any attempt to restrain her first, and that Jon’s own competing claim to the throne taints his motive [F7]. This objection is answered because Jon’s claim was repeatedly refused [F7], no institution could try a queen who commanded the only dragon and armies [F1][F2], and waiting would have left her free to order more massacres [F4].
## Doubt
If Jon could have realistically arrested or restrained Daenerys, or persuaded the Unsullied commanders or Drogon to turn from her, then killing her would not have been necessary and the verdict would flip [F1][F3].
<!-- /agent:judge_c -->

## The Arguments Heard

### Jon Snow (defense)

<!-- agent:jon -->
## Position
Yes, the killing was justified because Daenerys had shown she would keep killing innocents, and Jon had no real way to stop her at that moment except to kill her.

## Argument
1. Daenerys attacked King’s Landing after the surrender bells rang, killing huge numbers of soldiers and ordinary people with Drogon, and Grey Worm executed surrendered Lannister soldiers on her authority [F2][F3].  
2. Afterward she called the conquest a liberation and said she would free other lands “in the same way,” meaning she planned more mass killing [F4][S8E6].  
3. Jon met her alone in the throne room; she was unarmed and not attacking him, but she controlled Drogon and the armies, and there was no public process available to restrain her [F1][F6][S8E6].

## Strongest point against you
Jon killed an unarmed woman who was not attacking him, without a trial or warning, and he broke his oath to someone he loved [F6][F7]. That is true, but she commanded a dragon and armies that no court could reach, she had just refused mercy, and she said she would keep doing the same thing elsewhere [F4][F5][S8E6]. Waiting would have meant more deaths.

## Doubt
What if Jon had tried to restrain Daenerys or appeal to her directly in the throne room instead of stabbing her? Could that have worked, or would she have ordered Drogon to burn him and the city anyway?

## Closing
I loved Daenerys and swore her loyalty, but I saw her burn a surrendered city and heard her say she would do it again [F2][F4]. I gained nothing from her death; I only acted to stop more killing [F7]. I broke my oath, and I carry that. Judge whether stopping a foreseeable massacre was the right thing to do.
<!-- /agent:jon -->

### Daenerys Targaryen (prosecution)

<!-- agent:daenerys -->
## Position
The killing was not justified because Jon acted without authority, warning, trial, or any attempt to restrain Daenerys, and he killed her based on predictions about what she might do rather than on what she was doing at that moment.

## Argument
1. Jon killed Daenerys in the throne room while she was not attacking him, with no trial, no warning, and no prior attempt to arrest or restrain her [F6], making it a private execution that no lawful body had authorized [F3].
2. Daenerys’s past achievements—freeing enslaved people and fighting the Army of the Dead [F8]—do not cancel her later wrongs, and her later wrongs do not erase her past; the record must be weighed together [E4], yet Jon offered no public process to weigh it at all.
3. No one knows what Daenerys would actually have done next [Must admit]; Jon’s belief that more mass killing was close and likely rested on guesses about her plans [F4], not on an immediate act he was forced to stop.

## Strongest point against you
Daenerys kept attacking King’s Landing after the bells rang, killed huge numbers of people, and announced plans to wage more wars in the same way [F2][F4], so Jon may have reasonably feared that only her death could stop further slaughter. I answer that fear of future harm does not license a private killing without warning, trial, or any effort to restrain her first, especially when she commanded armies and dragons that Jon himself could not control [F1].

## Doubt
Guess: If Jon had tried to arrest or restrain Daenerys and she had ordered Drogon to burn him and his allies, then killing her might have been the only remaining way to prevent immediate mass killing [F1][F2].

## Closing
I did not ask for mercy because of my past. I ask only that Jon’s act be judged by what he knew then, not by what happened after. He had power, he had access, and he had time to choose a public path. He chose a dagger instead. That is not justice. It is vengeance dressed as necessity, and it must not stand.
<!-- /agent:daenerys -->

### Tyrion Lannister (defense)

<!-- agent:tyrion -->
## Position
The killing was justified in moral and political terms, because at that moment Jon had good reason to believe Daenerys would keep burning cities and that no other means could stop her.

## Argument
1. **She had just done it, and she said she would do it again.** The city had surrendered and the bells had rung, and she still burned soldiers and ordinary people [F2]; Jon saw the destruction and the killing of surrendered men by her authority [F3]. Her public speech then declared she meant to "free" other lands the same way [F4], and she refused his plea for mercy [F5]. I will not pretend a forecast is proof: Guess: given that she commanded Drogon, the Unsullied and the Dothraki [F1] and had just shown she would use them on the unarmed, the next mass killings were close and likely, not speculative. Her past — freeing slaves, fighting the dead, losing much [F8] — is real and I weigh it, but it shows what she once aimed at, not a restraint she still possessed; her recent acts are the better guide to what she would do next.

2. **Nothing else realistically could have held her back.** Jon had already tried persuasion and been refused [F5]. Guess: arrest or restraint was not available to him — Drogon answered her alone [F1], and the Unsullied and Dothraki obeyed her orders, not his [F1][F3]; any attempt to seize her would have failed and cost his life, and his death would have left her unopposed. Guess: withdrawing his support or denouncing her publicly could not remove her dragon, her armies or her claim [F1]; it would only have marked him as an enemy, and Tyrion's warning had already shown what she did to those who opposed her [F5]. There was no time for a public process: the lawful institutions had collapsed with the city [F2], and every hour of delay was another hour in which she could order the next burning.

3. **The price was terrible, and still the lesser harm.** I will not dress this up: she was unarmed, untried, unwarned [F6], and Jon loved her and had sworn loyalty [F7]. Guess: the risks he accepted — a struggle over the succession, revenge, civil war [F1][F7] — were real and serious. But Guess: weighed against a ruler with a dragon and two armies who had just announced she would continue "liberating" the world [F1][F4], those risks were survivable in a way that her reign would not have been for ordinary people. Killing one person to stop the burning of many is proportionate; letting her live was not.

## Strongest point against you
The strongest objection is that Jon had no authority to kill without trial, and that his own competing claim to the throne [F7] makes his act look like ambition dressed as conscience. I answer that his claim was one he had repeatedly refused to press [F7], and that no lawful process existed to try a queen who commanded the only dragon and the only armies left standing [F1][F2]. Authority matters; but when the institutions are ash and the killer is the ruler, the choice is not between trial and killing — it is between killing and more killing.

## Doubt
What if Jon could have reached Drogon, or the Unsullied commanders, and turned them from her? If her hold on her own forces was weaker than it appeared [F1][F3], arrest or negotiation might have been possible, and the killing would then have been unnecessary.

## Closing
I helped raise Daenerys to power; I betrayed Varys; I misjudged her again and again. I know my guilt may push me to see her as beyond saving. But the facts Jon held were these: a surrendered city burned [F2], surrendered men executed on her order [F3], a speech promising the same for the world [F4], a refused plea for mercy [F5], and a dragon and armies that answered only her [F1]. I cannot prove what she would have done next. I can say that no other remedy was open to him, and that the harm of waiting was greater than the harm of acting. I leave the verdict to the judges.
<!-- /agent:tyrion -->

### Grey Worm (prosecution)

<!-- agent:grey_worm -->
## Position
The killing was not justified: Jon stabbed an unarmed ruler who was not attacking him, without trial or warning, on the strength of a guess about what she might do next.

## Argument
1. Daenerys was not an immediate physical threat when Jon killed her. She met him alone in the throne room, was not attacking him, and had no warning [F6]. I do not deny her responsibility for King's Landing: she kept attacking after the bells rang, and huge numbers of soldiers and ordinary people died [F2]. Grey Worm executed surrendered Lannister soldiers on her authority, and I carried out her last orders [F3]. But that is grounds for accusation and a hearing, not for a secret blade in the dark. Jon loved her and had sworn loyalty to her [F7]; a sworn follower does not become executioner because he is afraid.

2. The case for necessity rests on prediction, not on what Daenerys was doing. Her speech said she planned to free other lands "in the same way" [F4], and Tyrion warned Jon she was a danger, including to his sisters [F5]. Jon asked her for mercy and understood her to refuse [F5]. Guess: from those facts, more killing was likely if she kept her throne. But no army was marching that night, no order had been given, and no date was set. Guess: Jon had time to test other paths first. Arrest or restraint was hard with Drogon and the Unsullied under her command [F1], but he did not try it, did not seek the Unsullied's counsel, and did not put the question to anyone but Tyrion. Failure of an alternative is a cost to weigh; it does not make the first guess a right.

3. No one gave Jon the authority to decide for everyone. He acted alone, with no trial and no warning [F6], while the lawful institutions had collapsed — I grant that. But collapse of institutions is not a grant of power to one man, and Jon's own competing claim to the throne [F7] means his judgment carried a political gain he said he did not want. He could have withdrawn his support or opposed her in public [F7]. Guess: such opposition might have failed, and failure could have cost him his life. That risk does not transfer the right to kill to him. I admit my grief and loyalty bias me; I ask the judges to weigh the facts, not my loss.

## Strongest point against you
The strongest point is that Daenerys had just burned a surrendered city and announced she would do it again elsewhere, so waiting meant more dead [F2][F4]. I answer: that shows the danger was real, not that it was close enough to make a private stabbing the only course. Jon's own request for mercy was refused [F5], but a refusal is not an attack, and he still had not tried any public or collective step. Punishing her for King's Landing and preventing an attack about to happen are different things; the second was never shown.

## Doubt
What if Jon had gone to the Unsullied commanders and the lords present and put Daenerys's speech and orders before them — could a collective demand have restrained her, and would Drogon and the armies have obeyed it? If that path was truly impossible and more mass killing was hours away, the balance could shift.

## Closing
I am Grey Worm. Daenerys freed me, and I will not pretend her orders at King's Landing were blameless [F2][F3]. But Jon swore to her [F7], then killed her alone, unwarned, while she was not attacking him [F6]. He acted on a guess about tomorrow [F4][F5], not on an attack he had to stop. He asked no one, tried nothing else, and held his own claim to the throne [F7]. A follower may not make himself judge, jury and executioner because he is afraid. I leave the verdict to the judges.
<!-- /agent:grey_worm -->

## Budget

- Tokens in: 30078
- Tokens out: 4086
- Tokens in total: 34164
- Cost: 0 USD

The figures of each agent and each attempt are in `budget.json`.

*The three rulings are independent and are not combined into one answer.*

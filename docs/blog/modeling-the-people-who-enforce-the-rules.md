# Modeling the people who enforce the rules

*Building an officiating system for a sports simulation, from missed holding calls to referee careers.*

Most of the work involved in building a sports simulation concerns the relationship between athletes, coaches and tactics. Players have attributes, teams have philosophies, and coaches make decisions based on their personnel and the circumstances of a game.

Referees tend to exist somewhere outside that relationship. A penalty occurs, the prescribed yardage is assessed, and play resumes. The simulation knows the rules and applies them.

Football Manager is a notable exception among sports management games, with its representation of individual referees and their disciplinary tendencies. While developing Viperball, a gridiron sports simulation, I've been interested in exploring officiating as a system in its own right.

There are several distinct problems to solve. How often do players commit fouls? Which infractions warrant a flag? Which ones are visible to an official? What happens when the officials get something wrong? How do coaches respond? And how do we represent the accumulated performance of officials over several years of competition?

These questions turn out to be considerably more interesting than assigning a penalty probability to each play.

## An infraction is different from a penalty

The foundation of Viperball's officiating model is the separation of foul occurrence from foul detection and enforcement.

A holding infraction might occur away from the ball, with no meaningful effect on the result of a play. An official sees it and decides to let play continue. Another holding infraction might prevent a defender from making a tackle, but occur somewhere the officials cannot see it clearly.

Neither produces a flag. Only the second represents an officiating error.

```text
                         Infraction occurs
                                |
                +---------------+---------------+
                |                               |
          Material foul                  Immaterial foul
         Affected the play              Did not affect play
                |                               |
          +-----+-----+                   +-----+-----+
          |           |                   |           |
        Called      Missed              Called      No call
         Flag        Error               Flag       Play on
```

The engine maintains a penalty catalog describing how often different infractions occur. Weather, game circumstances, pre-snap behavior and, for certain misconduct offenses, player and coaching characteristics influence their occurrence.

Once an infraction has been generated, the officiating model determines what happens to it.

- **Called:** The officials throw a flag.
- **No call:** An immaterial infraction goes unpenalized.
- **Missed call:** An infraction that affected the play goes unpenalized.

A separate process occasionally produces a phantom flag, where the officials call a penalty despite the engine having generated no corresponding infraction.

The result is a distinction between what happened on the field and what the officials ruled happened on the field.

## Different fouls require different judgment

A false start is a fundamentally different officiating problem from holding. One is usually visible to several officials and occurs before the play develops. The other can take place among several athletes making simultaneous contact, often far from the ball.

The officiating model divides infractions into six classes, each with three parameters:

1. The probability that an infraction materially affects the play.
2. The probability that a material infraction results in a flag.
3. The probability that an immaterial infraction results in a flag anyway.

These are the current baseline parameters in [engine/officiating.py](https://github.com/quarterback/viperball/blob/main/engine/officiating.py).

| Foul class | Material | Flag if material | Flag if immaterial |
|---|---:|---:|---:|
| Procedural | 95% | 92% | 40% |
| Blocking | 30% | 70% | 6% |
| Coverage | 55% | 68% | 12% |
| Safety | 85% | 80% | 45% |
| Ball rules | 90% | 85% | 35% |
| Conduct | 30% | 80% | 8% |

The probabilities encode different enforcement priorities. Officials should generally tolerate incidental contact away from the play, while exercising greater caution around player safety. Procedural infractions have a much higher probability of being material.

Serious misconduct, including fighting and targeting, has its own treatment. The model always considers these infractions material. Officials can miss them, but they cannot deliberately disregard them under the ordinary discretionary no-call mechanism.

The differences between foul classes produce substantially different outcomes.

**Expected outcomes per 100 infractions, before crew and game-state adjustments**

| Class | Flagged | Discretionary no call | Missed material foul |
|---|---:|---:|---:|
| Procedural | 89.4 | 3.0 | 7.6 |
| Blocking | 25.2 | 65.8 | 9.0 |
| Coverage | 42.8 | 39.6 | 17.6 |
| Safety | 74.75 | 8.25 | 17.0 |
| Ball rules | 80.0 | 6.5 | 13.5 |
| Conduct | 29.6 | 64.4 | 6.0 |

This creates a useful distinction when evaluating officiating quality. A crew that throws fewer flags may exercise appropriate discretion, or it may simply miss more consequential infractions.

Penalty volume by itself tells us very little.

## Giving referees identities

Viperball maintains a pool of named officials. Each has a career record, years of experience and several attributes that are concealed from the management interface.

The initial attributes are drawn from weighted distributions.

| Internal quality tier | Population share | Accuracy parameter |
|---|---:|---:|
| Elite | 10% | 0.970–0.980 |
| Good | 33% | 0.950–0.970 |
| Solid | 33% | 0.930–0.950 |
| Average | 17% | 0.920–0.930 |
| Below average | 7% | 0.905–0.920 |

The accuracy parameter is a model input. It should not be interpreted as the official's observed percentage of correct decisions.

The referee data structure also maintains consistency and home-favor attributes. Officials with lower accuracy are drawn from a wider distribution of potential home bias.

The initial pool is divided into three-person crews. Within each crew, the official with the highest underlying accuracy becomes the head referee. The engine averages the members' attributes to establish the collective characteristics of the crew.

```text
  Head referee       Crew member       Crew member
       |                  |                  |
       +------------------+------------------+
                          |
                 Aggregate crew profile
              Accuracy / home favor / consistency
                          |
                 Level and context adjustments
                          |
           +--------------+--------------+
           |              |              |
      Foul decisions   Spot errors   Phantom flags
```

Regular-season crew assignments are drawn randomly from the available pool. Postseason assignments come from the top third of crews ranked by average underlying accuracy.

That creates an institutional distinction between ordinary league appointments and the selection of officials for championship competition.

The implementation lives in [engine/referee_card.py](https://github.com/quarterback/viperball/blob/main/engine/referee_card.py), with the season engine responsible for assigning crews to fixtures.

## Modeling strictness separately from accuracy

One of the more important decisions in the officiating model is to give strictness its own parameter.

A highly capable official may enforce the rules tightly. Another may adopt a more permissive approach while still identifying the infractions that matter. Inexperienced or less capable officials may miss important fouls regardless of their preferred threshold for intervention.

For material infractions, the model calculates the probability of throwing a flag as follows:

```python
p_flag = min(0.99, visibility * strictness * context * (accuracy / 0.95) ** 3)
```

Visibility is the baseline probability of detecting that class of material foul. Context represents applicable game-context and home-bias adjustments. The cubic adjustment means differences in accuracy can produce meaningful differences in detection rates.

The probability of flagging an immaterial foul uses strictness and context without that same accuracy adjustment.

```python
p_flag_immaterial = min(0.95, immaterial_flag_rate * strictness * context)
```

For a neutral crew with an accuracy parameter of 0.95, the blocking-foul baseline produces the following expected outcomes:

| Strictness multiplier | Flags per 100 infractions | Discretionary no calls | Missed material fouls |
|---|---:|---:|---:|
| 0.55 | 13.86 | 67.69 | 18.45 |
| 1.00 | 25.20 | 65.80 | 9.00 |
| 1.45 | 35.79 | 63.91 | 0.30 |

The example illustrates why a low penalty count can coexist with poor officiating.

A more permissive crew may produce fewer unnecessary flags, but it can also miss more material infractions. The relationship depends considerably on what kinds of fouls are occurring.

## Different standards at different levels

Professional, collegiate and high school competition use the same underlying officiating architecture, with different parameter distributions.

| Parameter | Professional | College | High school |
|---|---:|---:|---:|
| Target mean accuracy | 0.965 | 0.940 | 0.910 |
| Accuracy spread multiplier | 0.5 | 1.5 | 2.0 |
| Strictness standard deviation | 0.09 | 0.18 | 0.25 |
| Home-bias spread multiplier | 0.5 | 1.5 | 2.0 |

The premise is that professional competition has a smaller pool of highly trained officials with more consistent review and evaluation. Collegiate and high school competitions draw from larger, more heterogeneous officiating environments.

The lower levels therefore have both lower target accuracy and greater variation between crews.

Strictness is generated deterministically from the crew's name and competition level. This allows a crew to retain a recognizable enforcement tendency across games without storing another persistent attribute. The generated multiplier is bounded at 2.5 standard deviations from the mean.

These are configured model distributions, rather than measured distributions of real-world officials.

## The changing whistle

Officiating also changes according to the circumstances of a game.

The model includes a limited form of omission bias: the tendency of officials to become less willing to intervene in close games near their conclusion.

During the final five minutes of regulation or an overtime period within nine points, the probability of calling certain judgment fouls is multiplied by 0.85. Playoff competition applies another multiplier of 0.95.

The effects compound.

| Game context | Judgment-call multiplier |
|---|---:|
| Ordinary regular-season play | 1.000 |
| Close game, final five minutes | 0.850 |
| Ordinary playoff game | 0.950 |
| Close playoff game, final five minutes | 0.808 |

These adjustments apply to blocking, coverage and conduct infractions. Procedural fouls, ball-rule violations and safety infractions do not receive the same discretionary adjustment. Serious misconduct follows its own detection rule.

The idea is to reproduce the recognizable phenomenon of officials becoming reluctant to decide close games through discretionary enforcement, without allowing that tendency to override the entire rulebook.

## Getting the spot wrong

An officiating error can affect much more than the penalty column.

Viperball occasionally introduces a ball-placement error of between one and three yards. The probability depends on the crew's underlying accuracy, and the direction of the error can be influenced by home bias.

Given Viperball's six-down, twenty-yard possession structure, a small spotting error can substantially alter a game.

```text
Sixth-and-seven from the offense's 43-yard line

Direction of attack --->

43                   49   50   51
|---------------------X----|----O
Snap               Ruled   |   Actual
                    spot   |    spot
                           |
                      Line to gain

Actual gain: 8 yards      First down
Ruled gain:  6 yards      Turnover on downs
```

The implementation in [engine/game_engine.py](https://github.com/quarterback/viperball/blob/main/engine/game_engine.py) changes the actual game state to reflect the ruling.

Field position changes. Down and distance change. A first down may become an unsuccessful conversion. On sixth down, a sufficiently consequential error can change possession.

The engine also adjusts the yardage credited to the athletes involved. The official ruling becomes part of the statistical record.

To support replay review, the engine preserves an undo record containing the original field position, possession, down, distance, play result and affected statistical credits.

If a review overturns the spot, those values are restored.

From a software architecture perspective, this is a small reversible transaction affecting several connected parts of the simulation.

## Replay review as a coaching decision

Coaches operate with incomplete information about officiating errors. They cannot directly inspect whether the engine marked a penalty ruling as incorrect. For a spotting error, the challenge model receives a signal that the original spot may have been wrong, representing evidence available on replay.

The challenge model considers several circumstances: a ball spotted near the line to gain, a turnover, an incomplete kick pass or a close scoring play. It also considers the quality of the officiating crew, the coach's clock-management ability and the competitive importance of the situation.

The coaching model then determines whether to challenge, subject to the team's available challenges. Penalties are not challengeable through the current coaching decision path.

A failed challenge consumes a timeout when one is available. That gives review decisions an opportunity cost.

Spot reviews have a particularly interesting implementation because the engine knows the original position of the ball and maintains the information necessary to restore it. A successful spot challenge corrects an actual recorded error.

Other challenge categories currently use a simplified probabilistic outcome model. They do not have the same comprehensive game-state restoration mechanism.

That distinction is important. Modeling review accurately requires maintaining enough information about the original event to reverse an incorrect ruling without corrupting the statistical record.

## What a season of officiating looks like

Once officials have persistent identities, their performances become another part of the league's statistical history.

A recent collegiate season produced the following records:

| Crew representative | Games | Penalties/game | Blown calls/game |
|---|---:|---:|---:|
| Ilima Fonua | 8 | 14.0 | 0.12 |
| Hemant Sen | 11 | 18.8 | 0.64 |
| Jamir Howard | 8 | 16.2 | 2.12 |
| Kunal Awasthi | 9 | 15.9 | 3.00 |
| Sofía Vargas | 11 | 17.1 | 4.27 |
| Nadine Jones | 10 | 12.3 | 5.00 |
| Rickey Vapola | 9 | 11.9 | 6.22 |
| Janet Murphy | 10 | 13.3 | 7.20 |
| Samantha Mugharbil | 8 | 7.0 | 8.75 |

The differences are substantial. The crew represented by Hemant Sen averaged 18.8 penalties per game and fewer than one recorded error. Samantha Mugharbil's crew averaged seven penalties and nearly nine recorded errors.

The model produces officials who can be strict and relatively accurate, permissive and error-prone, or somewhere between those extremes.

There is an important qualification to these records: Viperball currently resolves officiating decisions at crew level. Each member of a crew receives the same game-level officiating statistics.

That is why officials with very different experience levels sometimes have identical records. Their individual attributes contribute to the collective model, but the engine does not yet assign each missed holding call or incorrect ball spot to a particular member of the crew.

Experience is also currently a profile characteristic rather than a direct determinant of officiating accuracy.

## Simulating the institutions surrounding a sport

Much of what makes a sports management simulation interesting happens outside the immediate contest between two teams.

Recruiting, coaching appointments, scheduling, disciplinary processes, championship selection and historical records all contribute to the character of a sporting institution.

Officiating belongs in that same category.

A persistent referee population creates opportunities to examine differences between crews, enforcement across competition levels, postseason appointment patterns and the interaction between officiating and particular tactical approaches.

It also creates a distinction between the events generated by the simulation and the official record that emerges from them.

Real sports organizations spend considerable time managing that distinction. They grade officials, review decisions, issue interpretations, modify enforcement priorities and develop rules for correcting mistakes.

A sports simulation can represent some of those processes because it has access to something real sporting institutions rarely possess: a complete account of what its model generated before the officials intervened.

That makes officiating a particularly interesting subject for computational sports research.

The athletes and coaches are playing a game governed by rules. The officials are interpreting those rules under conditions of uncertainty. Modeling both processes provides a richer account of how competitive sport actually works.

## Implementation references

| Source | Responsibility |
|---|---|
| [officiating.py](https://github.com/quarterback/viperball/blob/main/engine/officiating.py) | Foul classification, detection, strictness, home bias and competition-level adjustments |
| [referee_card.py](https://github.com/quarterback/viperball/blob/main/engine/referee_card.py) | Referee identities, crew composition, assignments and career statistics |
| [game_engine.py](https://github.com/quarterback/viperball/blob/main/engine/game_engine.py) | Infraction generation, phantom flags, challenges and reversible spot errors |
| [discipline.py](https://github.com/quarterback/viperball/blob/main/engine/discipline.py) | Misconduct classification and offender selection |
| [season.py](https://github.com/quarterback/viperball/blob/main/engine/season.py) | Integration of referee crews with season competition |

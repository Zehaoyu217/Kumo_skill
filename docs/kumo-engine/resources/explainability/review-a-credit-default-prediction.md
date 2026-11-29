> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Review a credit default prediction

> Trace a flagged account to its monthly statements, signed graph walks, and the limits of a model explanation.

An analyst opens Account 17868 because its estimated probability of default is **56.4%**, above the review cutoff of 50%.
The account subsequently defaulted in October.
That outcome tells us the flag was correct in this case.
To understand the prediction, start with the six statements available when the model scored it.

This worked example uses a research credit-review prototype built around Kumo Engine output.
Its account selector, field panels, and review workflow are application features.
The displayed probability comes from the model's calibrated output.
The relevant-walk method requires a compatible Engine source build; it is separate from the released [Model Explainability artifacts](https://docs.nvidia.com/sdgm/kumo-engine/user-code-guide/train-a-model/model-explainability).

## Start with the records

Account 17868 connects to statements from April through September 2005.
September's statement, record 107213, records a repayment status of one month late, a bill of NT\$190,105, and a previous payment of NT\$0.
These are recorded inputs, before any explanation is computed.

![Account 17868 links to six statements from April through September 2005. September records a one-month delay, NT\$190,105 billed, and NT\$0 previously paid. The model estimates 56.4% default probability; default is observed later in October.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/4a1dae7686924e537e0307bfc9e170da6d7f54de98a527b00bde958ebddc2529/assets/xai-credit-account-timeline.svg)

First confirm the account, statement identifiers, and information cutoff against the source records.
Then distinguish three questions:

1. Was the statement available to the model at the prediction cutoff?
2. How did its encoded information contribute to the score?
3. How would a small numerical input change affect that score?

A linked statement establishes context; it does not by itself establish contribution or direction.

## Follow September through two updates

The local graph places September alongside the other five statements linked to Account 17868.
Before following a route, distinguish the source record from its encoding: the model transforms the statement's columns into a numerical vector that also carries representation components such as timing.
The side-by-side view highlights that one vector inside the sampled context.

![Schematic of Account 17868 connected to its six sampled monthly statements beside September statement 107213 and its encoded vector. The three visible source fields are repayment code 1, bill NT\$190,105, and previous payment NT\$0. The vector includes additional representation components.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/99bb800e45485cbb3ae0e5f3c1056e3a1b0b07225973c84ace478957cb463098/assets/xai-credit-local-graph-source.svg)

The model updates the representations of accounts and statements in two message-passing rounds.
September's information can reach the final account representation by two routes:

1. Send it to the account in the first round, then update the account again.
2. Update the statement in the first round, then send that updated information to the account.

The stored walk attribution assigns **+0.128** to the first route and **+0.607** to the second, rounded to three decimals.
Together they account for **+0.735 raw-logit units** for September's encoded source.
Both signs point toward a higher raw default score.

![Two routes carry September's encoded statement into the account score. Sending first and then updating the account contributes +0.128 raw-logit units. Updating the statement first and then sending contributes +0.607 raw-logit units. Together they contribute +0.735 raw-logit units for that encoded source.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/c5735e8831e47f50463e4f092e53b3fb13d0f3c5dddf9ad1e2daedb44227e3c3/assets/xai-credit-september-routes.svg)

For this account, the route through September's first-round statement update received the larger allocation: +0.607 versus +0.128.
The analyst can now check the late-payment code and zero previous payment against the recorded statement, then ask a model reviewer to inspect how that update used September's encoded information.
This connects a source record to a particular learned calculation, rather than stopping at a ranking that says September mattered.
It does not show that changing the update order would improve the prediction.
The routes are paths through the learned computation, rather than additional financial transactions.
See [Relevance scores and graph walks](/sdgm/kumo-engine/resources/explainability/relevance-scores-and-graph-walks) for the redistribution rule and compatibility requirements.

## Reconcile the units before interpreting the fields

The route values explain an uncalibrated **raw logit**, rather than percentage points of default probability.
The model calibrates the final raw score before the prototype displays 56.4%.
Positive source contributions can exceed the final raw score because other contributions are negative.
Bias terms, statement timing, and numerical residuals also belong in the accounting.

September's encoded-source allocation includes more than the three fields visible in the prototype's monthly panel.
Do not expect a sum of those visible field allocations to equal +0.735.
Likewise, a field's relevance and its gradient answer different questions: relevance allocates score to the recorded value; a gradient measures local numerical sensitivity.
The prototype's signed field gradients for this binary prediction are application research calculations, separate from Engine's regression-only numerical sensitivity path.
For a discrete repayment code, test another allowed value by rescoring rather than treating the local slope as a guaranteed effect of a whole-code change.
Continue with [Gradients and local subgraphs](/sdgm/kumo-engine/resources/explainability/gradients-and-local-subgraphs).

## Decide what the review establishes

Tie the explanation to the saved prediction, model checkpoint, and sampled graph before comparing cases.
Check that all score components reconcile and evaluate the explanation on additional known cases, including incorrect flags and missed defaults.
Accounting agreement checks the allocation; removal tests and other controlled comparisons examine whether it describes the model's behavior faithfully.

This case supports a bounded statement: September's recorded information received positive relevance along two model routes for a correctly flagged account.
It does not establish that the statement caused default, that the probability is calibrated for another population, or that the explanation is sufficient for a credit decision.
Use the [Explainability overview](/sdgm/kumo-engine/resources/explainability/overview) to define the evidence your domain reviewer needs before selecting a model architecture.

## Appendix: training and review assumptions

This example uses the [Taiwan credit-card default dataset](https://doi.org/10.24432/C55S3H), accessed through PaMIR 0.4.0 and reshaped into accounts and monthly statements.
The retained run configuration and case output establish the following conditions.
These are conditions for interpreting this example, rather than a recommended credit-model training recipe.

| Condition                                          | Configuration or check for this example                                                                                                                                                                                                                                                                                 | What it establishes                                                                                                                                                                               |
| -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Separate model development and evaluation accounts | A seeded random account split contains 16,800 training accounts, a 4,200-account development-validation pool, and 9,000 held-out accounts. The fit divides that pool into 2,100 accounts for checkpoint selection and calibration and 2,100 for internal diagnostics. Account 17868 belongs to the held-out population. | This account was evaluated outside the development accounts. The split is not a test of performance on a later population or time period.                                                         |
| Define the prediction and available inputs         | Dataset-supplied next-month default labels are scored at October 1, 2005. Inputs are credit limit and April through September repayment status, bill amount, and payment amount. Month timestamps use the first day of each month.                                                                                      | All six constructed statement dates precede the cutoff. This reconstruction does not prove that an operational data feed would make each value available at the same time.                        |
| Preserve input units                               | Monetary values are divided by a fixed 100,000 before encoding. Repayment codes are left numerical; zero imputation is configured, and the supplied feature inputs are complete.                                                                                                                                        | Monetary conversion does not learn a scale from held-out amounts. A slope for a discrete repayment code still needs a separate rescoring test for a whole-code change.                            |
| Use a compatible trained model                     | The retained configuration has two message-passing layers, 32 channels, mean aggregation, ReLU, no normalization, and learned biases. It configures one CPU training trial with binary cross-entropy, a maximum of 10 epochs, and early stopping.                                                                       | The architecture fits the GNN-LRP profile, including bias accounting. It does not satisfy the bias-free requirement for degree-T decomposition.                                                   |
| Keep scoring and explanation identities aligned    | The captured case uses CPU scoring with one account per batch and one worker. It records the checkpoint and sampled-graph identities, the selected default label, and a fitted Platt calibrator.                                                                                                                        | The two routes belong to this prediction's raw default logit. The calibrator produces the displayed probability separately.                                                                       |
| Check the retained calculation                     | The saved release reports score and probability replay for 20 featured accounts and finite-difference agreement for 380 field-gradient checks. Account 17868's ledger includes bias, timing, and numerical terms.                                                                                                       | These checks support identity, numerical reconstruction, and local slope interpretation. They do not establish causal effects, explanation faithfulness, or suitability for a regulated decision. |

Treat predictive quality, probability calibration for the intended population, and the explanation's usefulness to a domain reviewer as separate evaluations.
The held-out Engine ROC-AUC for this run is 0.774; a gradient-boosting baseline on the same account split scores 0.784.
The walkthrough demonstrates traceability through a GNN, rather than an accuracy advantage over that baseline.
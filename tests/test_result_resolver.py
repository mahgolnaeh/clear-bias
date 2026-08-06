"""Tests for TaneriResultResolver, built from the exact stored
prompt_step_result.raw_response content for steps 3-9 of four real
runs (not paraphrased): run 1 (everything confirmed at prompt 9),
run 9 (all five domains carried forward, prompt 9 states none of
them), and run 12 / run 14 (Domain 2 branch disagreement at prompt
4, resolved differently depending on whether prompt 9 tags its own
d2 row).
"""

from clear_bias.pipeline import result_resolver


def _response(content):
    return {"choices": [{"message": {"content": content}}]}


def _steps(step_to_content):
    return {n: _response(c) for n, c in step_to_content.items()}


# ---- run 1 (Costa 2003) ----
RUN1_STEP3 = """\nOutcome Name: All-cause mortality

1.1. Was the allocation sequence random?
   - Response: No information
   - Reason: The article mentions that patients were randomized, but it does not provide specific details on the method used to generate the random allocation sequence.

1.2. Was the allocation sequence concealed until participants were enrolled and assigned to interventions?
   - Response: No information
   - Reason: The article does not detail how the allocation was concealed, such as using opaque envelopes or a central randomization service.

1.3. Did baseline differences between intervention groups suggest a problem with the randomization process?
   - Response: Some concerns
   - Reason: There was a baseline difference in leukocyte count between groups (higher in the penicillin group), which may indicate issues in randomization, although other baseline characteristics were similar.

Overall Risk of Bias for Domain 1: Some concerns"""
RUN1_STEP4 = """\nConsidering the effect of assignment to intervention:

### Outcome Name: All-cause mortality (effect of assignment to intervention)

2.1. Were participants aware of their assigned intervention during the trial?
   - Response: Probably yes
   - Reason: The text does not mention blinding of participants; thus, it's reasonable to assume they might have been aware of the intervention.

2.2. Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?
   - Response: Probably yes
   - Reason: The text does not specify blinding for carers or those delivering the intervention, suggesting they may have been aware.

2.3. If yes/probably yes to 2.1 or 2.2: Were there deviations from the intended intervention that arose because of the trial context?
   - Response: No information
   - Reason: There is no data in the article indicating deviations due to the trial context.

2.4. If yes/probably yes to 2.3: Were these deviations likely to have affected the outcome?
   - Response: Not applicable

2.5. If yes/probably yes to 2.4: Were these deviations from intended intervention balanced between groups?
   - Response: Not applicable

2.6. Was an appropriate analysis used to estimate the effect of assignment to intervention?
   - Response: Yes
   - Reason: The study reports using intention-to-treat analysis, which is appropriate for assessing the effect of assignment to intervention.

2.7. If no/probably no to 2.6: Was there potential for a substantial impact (on the result) of the failure to analyse participants in the group to which they were randomized?
   - Response: Not applicable

### Risk of Bias Judgment for Effect of Assignment: Some concerns

The risk of bias due to deviations from intended interventions is rated as "Some concerns" due to possible lack of blinding and insufficient information about deviations. 

---

Considering the effect of adhering to intervention:

### Outcome Name: All-cause mortality (effect of adhering to intervention)

2.1. Were participants aware of their assigned intervention during the trial?
   - Response: Probably yes
   - Reason: As in the assignment assessment, the lack of blinding suggests participants were likely aware.

2.2. Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?
   - Response: Probably yes
   - Reason: The same reasoning applies to carers and intervention deliverers.

2.3. If Yes/probably yes to 2.1 or 2.2: Were important non-protocol interventions balanced across intervention groups?
   - Response: No information
   - Reason: There is no information provided regarding non-protocol interventions.

2.4. Were there failures in implementing the intervention that could have affected the outcome?
   - Response: No information
   - Reason: The article does not specify implementation failures.

2.5. Was there non-adherence to the assigned intervention regimen that could have affected participants' outcomes?
   - Response: No information
   - Reason: The article does not describe levels of adherence to the interventions.

2.6. If no/probably no to 2.3, or Yes/probably yes to 2.4 or 2.5: Was an appropriate analysis used to estimate the effect of adhering to the intervention?
   - Response: Not applicable

### Risk of Bias Judgment for Effect of Adhering: Some concerns

Overall, for the effect of adhering to intervention, risk of bias is rated as "Some concerns" due to the lack of information on blinding, adherence, and intervention implementation."""
RUN1_STEP5 = """\nOutcome Name: All-cause mortality

3.1. Were data for this outcome available for all, or nearly all, participants randomized?
   - Response: Probably yes
   - Reason: The article states that an intention-to-treat analysis was used, indicating that data for all or nearly all participants were likely included.

3.2. If No/probably no to 3.1: Is there evidence that the result was not biased by missing outcome data?
   - Response: Not applicable

3.3. If No/probably no to 3.2: Could missingness in the outcome depend on its true value?
   - Response: Not applicable

3.4. If Yes/probably yes to 3.3: Is it likely that missingness in the outcome depended on its true value?
   - Response: Not applicable

### Risk of Bias Judgment for Domain 3: Low

The risk of bias due to missing outcome data is judged to be "Low" because the trial reports an intention-to-treat analysis, suggesting comprehensive data inclusion."""
RUN1_STEP6 = """\nOutcome Name: All-cause mortality

4.1. Was the method of measuring the outcome inappropriate?
   - Response: No
   - Reason: The outcome, all-cause mortality, is objective and not prone to measurement bias.

4.2. Could measurement or ascertainment of the outcome have differed between intervention groups?
   - Response: No
   - Reason: Given the objective nature of mortality, it's unlikely that measurement differed between groups.

4.3. If No/probably no to 4.1 and 4.2: Were outcome assessors aware of the intervention received by study participants?
   - Response: Yes
   - Reason: There is no indication of assessor blinding mentioned in the article.

4.4. If yes/probably yes to 4.3: Could assessment of the outcome have been influenced by knowledge of intervention received?
   - Response: No
   - Reason: As all-cause mortality is a definitive outcome, it's unlikely to be influenced by assessor knowledge.

### Risk of Bias Judgment for Domain 4: Low

The risk of bias in measurement of the outcome is deemed "Low" due to the objective nature of the outcome (mortality), which reduces potential bias from assessor awareness."""
RUN1_STEP7 = """\nOutcome Name: All-cause mortality

5.1. Were the data that produced this result analysed in accordance with a pre-specified analysis plan that was finalized before unblinded outcome data were available for analysis?
   - Response: No information
   - Reason: The article does not mention a pre-specified analysis plan or provide a trial registration number.

5.2. Is the numerical result being assessed likely to have been selected, on the basis of the results, from multiple eligible outcome measurements?
   - Response: No
   - Reason: Mortality is a definitive and singular outcome measurement, so there's little opportunity for outcome selection bias.

5.3. Is the numerical result being assessed likely to have been selected, on the basis of the results, from multiple eligible analyses of the data?
   - Response: No information
   - Reason: The article does not detail multiple analyses or justify specific analysis choices for the mortality outcome.

### Risk of Bias Judgment for Domain 5: Some concerns

The risk of bias in selection of the reported result is "Some concerns" due to the lack of information on a pre-specified analysis plan and potential for selective reporting."""
RUN1_STEP8 = """\n**Overall Predicted Direction of Bias:** Unpredictable  
- Reason: The information available does not clearly indicate a consistent direction for any potential bias.

**Overall Risk-of-Bias Judgment:** Some concerns  
- Reason: This judgment is due to uncertainties and lack of information in several domains, particularly concerning the randomization process, deviations from interventions, and reporting of the analysis plan, which introduce some concerns about the overall reliability of the results."""
RUN1_STEP9 = """\nHere is the final risk of bias assessment in table format:

| **Domain**                          | **Risk of Bias Judgment** | **Reason**                                                                                                                                               |
|-------------------------------------|---------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Domain 1: Risk of bias arising from the randomization process** | Some concerns              | Lack of detailed information on randomization and allocation concealment; baseline imbalance in leukocyte count.                                         |
| **Domain 2: Risk of bias due to deviations from the intended interventions (effect of assignment to intervention)** | Some concerns              | Possible lack of blinding; inadequate information on protocol deviations.                                                                                |
| **Domain 3: Risk of bias due to missing outcome data**           | Low                        | Intention-to-treat analysis suggests comprehensive data inclusion.                                                                                      |
| **Domain 4: Risk of bias in measurement of the outcome**         | Low                        | Objective nature of mortality outcome reduces potential measurement bias.                                                                               |
| **Domain 5: Risk of bias in selection of the reported result**   | Some concerns              | No information on pre-specified analysis plan; potential for selective reporting.                                                                       |

**Overall Predicted Direction of Bias:** Unpredictable

**Overall Risk-of-Bias Judgment:** Some concerns

This table consolidates the assessment, noting key reasons for each domain's judgment."""
RUN1_STEPS = _steps({3: RUN1_STEP3, 4: RUN1_STEP4, 5: RUN1_STEP5, 6: RUN1_STEP6, 7: RUN1_STEP7, 8: RUN1_STEP8, 9: RUN1_STEP9})

# ---- run 9 (Zheng 2021) ----
RUN9_STEP3 = """\n### Outcome Name: Net weight loss (kilograms)

#### 1.1. Was the allocation sequence random?
- **Response:** Probably yes
- **Reason:** The article states that randomization was performed using a "computer-generated scheme." However, there is no detailed information on the sequence generation process, such as whether a truly random component was used.

#### 1.2. Was the allocation sequence concealed until participants were enrolled and assigned to interventions?
- **Response:** Probably no
- **Reason:** The article does not provide specific details about the concealment of the allocation sequence, such as the use of opaque envelopes or central randomization. The lack of this information suggests that concealment might not have been adequately ensured.

#### 1.3. Did baseline differences between intervention groups suggest a problem with the randomization process?
- **Response:** No
- **Reason:** According to Table 1 in the article, there are no significant baseline differences between intervention groups, suggesting that the randomization process probably worked correctly in terms of achieving balance.

### Risk-of-bias judgement for Domain 1: Some concerns

- The potential lack of allocation concealment and insufficient details about the randomization process contribute to some concerns regarding the risk of bias."""
RUN9_STEP4 = """\n### **Effect of Assignment to Intervention**

#### 2.1. Were participants aware of their assigned intervention during the trial?
- **Response:** Probably yes
- **Reason:** The article does not mention any blinding of participants, making it likely they were aware of their group allocation, especially as interventions were distinct (CI vs. BI).

#### 2.2. Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?
- **Response:** Probably yes
- **Reason:** There is no indication of blinding for carers or healthcare providers, indicating they were likely aware of the assignments.

#### 2.3. If yes/probably yes to 2.1 or 2.2: Were there deviations from the intended intervention that arose because of the trial context?
- **Response:** No information
- **Reason:** The article does not report on any deviations from the protocol or whether the trial context led to such deviations.

#### 2.4. If yes/probably yes to 2.3: Were these deviations likely to have affected the outcome?
- **Response:** Not applicable

#### 2.5. If yes/probably yes to 2.4: Were these deviations from intended intervention balanced between groups?
- **Response:** Not applicable

#### 2.6. Was an appropriate analysis used to estimate the effect of assignment to intervention?
- **Response:** Yes
- **Reason:** An intention-to-treat analysis was conducted, which is appropriate for assessing the effect of assignment to intervention.

### Risk-of-bias judgement for Effect of Assignment to Intervention: Some concerns

---

### **Effect of Adhering to Intervention**

#### 2.1. Were participants aware of their assigned intervention during the trial?
- **Response:** Probably yes
- **Reason:** It was likely that participants were aware due to lack of reported blinding.

#### 2.2. Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?
- **Response:** Probably yes
- **Reason:** The article lacks details on blinding carers, suggesting awareness of intervention assignments.

#### 2.3. [If applicable:] If Yes/probably yes to 2.1 or 2.2: Were important non-protocol interventions balanced across intervention groups?
- **Response:** No information
- **Reason:** No information on non-protocol interventions or their balance across groups is provided.

#### 2.4. [If applicable:] Were there failures in implementing the intervention that could have affected the outcome?
- **Response:** No information
- **Reason:** The article does not discuss any failures in implementing the intervention.

#### 2.5. [If applicable:] Was there non-adherence to the assigned intervention regimen that could have affected participants' outcomes?
- **Response:** No information
- **Reason:** The article does not specify non-adherence rates.

#### 2.6. If no/probably no to 2.3, or Yes/probably yes to 2.4 or 2.5: Was an appropriate analysis used to estimate the effect of adhering to the intervention?
- **Response:** Not applicable

### Risk-of-bias judgement for Effect of Adhering to Intervention: Some concerns

Overall, the risk of bias due to deviations from intended interventions is noted as having some concerns, primarily due to lack of information about blinding and potential deviations."""
RUN9_STEP5 = """\n### Domain 3: Risk of Bias due to Missing Outcome Data

#### 3.1 Were data for this outcome available for all, or nearly all, participants randomized?
- **Response:** Probably yes
- **Reason:** The article reports that 81 out of the initial cohort completed the study protocol, suggesting a low attrition rate. This meets the typical threshold for "nearly all" in a continuous outcome context.

#### 3.2 If no/probably no to 3.1: Is there evidence that the result was not biased by missing outcome data?
- **Response:** Not applicable

#### 3.3 If no/probably no to 3.2: Could missingness in the outcome depend on its true value?
- **Response:** Not applicable

#### 3.4 If yes/probably yes to 3.3: Is it likely that missingness in the outcome depended on its true value?
- **Response:** Not applicable

### Risk-of-bias judgement for Domain 3: Low

The data for net weight loss were available for nearly all participants, with no significant issues regarding missing outcome data that could introduce bias."""
RUN9_STEP6 = """\n### Domain 4: Risk of Bias in Measurement of the Outcome

#### 4.1 Was the method of measuring the outcome inappropriate?
- **Response:** No
- **Reason:** Net weight loss in kilograms is a standard, objective, and typically valid method for measuring this outcome.

#### 4.2 Could measurement or ascertainment of the outcome have differed between intervention groups?
- **Response:** Probably no
- **Reason:** The article does not indicate any differences in how weight was measured between groups. It is likely that standardized procedures were used across both groups.

#### 4.3 If no/probably no to 4.1 and 4.2: Were outcome assessors aware of the intervention received by study participants?
- **Response:** Probably yes
- **Reason:** There is no mention of blinding of outcome assessors in the article, suggesting they might have been aware of the intervention assignments.

#### 4.4 If yes/probably yes to 4.3: Could assessment of the outcome have been influenced by knowledge of intervention received?
- **Response:** No
- **Reason:** Weight measurement is objective and not subject to bias from knowledge of intervention since it does not require subjective judgment.

#### 4.5 If yes/probably yes to 4.4: Is it likely that assessment of the outcome was influenced by knowledge of intervention received?
- **Response:** Not applicable

### Risk-of-bias judgement for Domain 4: Low

The method of measuring weight is objective and unlikely to have been influenced by knowledge of the intervention, despite assessors potentially being aware of the group assignments."""
RUN9_STEP7 = """\n### Domain 5: Risk of Bias in Selection of the Reported Result

#### 5.1 Were the data that produced this result analysed in accordance with a pre-specified analysis plan that was finalized before unblinded outcome data were available for analysis?
- **Response:** No information
- **Reason:** The article does not provide details about a pre-specified analysis plan or mention of trial registration (e.g., ClinicalTrials.gov), making it unclear whether the analysis followed a pre-determined plan.

#### 5.2 Is the numerical result being assessed likely to have been selected, on the basis of the results, from multiple eligible outcome measurements within the outcome domain?
- **Response:** Probably no
- **Reason:** The outcome (net weight loss) is straightforward and typically measured in a singular manner (kilograms), reducing the likelihood of selective reporting based on multiple measurements.

#### 5.3 Is the numerical result being assessed likely to have been selected, on the basis of the results, from multiple eligible analyses of the data?
- **Response:** Probably no
- **Reason:** There is no evidence in the article to suggest multiple analytic strategies were employed and selectively reported, especially given the clear reporting of net weight loss results.

### Risk-of-bias judgement for Domain 5: Some concerns

The absence of a documented pre-specified analysis plan contributes to some concerns regarding potential selection of reported results, although there is no specific evidence of selective reporting within the study."""
RUN9_STEP8 = """\n### Overall Predicted Direction of Bias
- **Unpredictable**

### Overall Risk-of-Bias Judgement
- **Some concerns**

The primary concerns arise from potential issues with the randomization process, lack of blinding, and absence of a pre-specified analysis plan. However, no significant evidence suggests a clear direction of bias favoring either the experimental or comparator group."""
RUN9_STEP9 = """\nCertainly! Here is the finalized risk of bias assessment in table format:

| **Domain**                              | **Question**                                                                 | **Response**       | **Reason**                                                                                             |
|-----------------------------------------|----------------------------------------------------------------------------|--------------------|--------------------------------------------------------------------------------------------------------|
| **Randomization Process**               | 1.1 Was the allocation sequence random?                                      | Probably yes       | Randomization was stated as computer-generated, but no detailed information was provided.              |
|                                         | 1.2 Was the allocation sequence concealed until participants were enrolled? | Probably no        | No specific details on concealment methods (e.g., opaque envelopes or central randomization) provided. |
|                                         | 1.3 Did baseline differences suggest a problem with the randomization?      | No                 | No significant baseline imbalances were reported.                                                      |
| **Deviations from Intended Interventions (Effect of Assignment)** | 2.1 Were participants aware of their assigned intervention during the trial?   | Probably yes       | No blinding of participants was mentioned.                                                              |
|                                         | 2.2 Were carers aware of participants' assigned intervention?               | Probably yes       | No mention of carers being blinded to interventions.                                                  |
|                                         | 2.3 Were there deviations due to the trial context?                         | No information     | The article does not provide information on deviations due to the trial context.                       |
|                                         | 2.6 Was an appropriate analysis used for the effect of assignment?          | Yes                | An intention-to-treat analysis was performed.                                                          |
| **Deviations from Intended Interventions (Effect of Adhering)**   | 2.3 Were important non-protocol interventions balanced?                     | No information     | No information on non-protocol interventions was provided.                                             |
|                                         | 2.4 Were there failures in implementing the intervention?                   | No information     | The article does not discuss implementation failures.                                                  |
|                                         | 2.5 Was there non-adherence impacting outcomes?                             | No information     | Non-adherence rates were not specified.                                                                |
| **Missing Outcome Data**                | 3.1 Were data available for all participants?                               | Probably yes       | 81 participants completed the study, indicating low attrition.                                         |
| **Measurement of the Outcome**          | 4.1 Was the measurement method inappropriate?                               | No                 | Net weight loss is a standard, objective measure.                                                      |
|                                         | 4.2 Could measurement have differed between groups?                         | Probably no        | Measurement procedures were likely standardized across both groups.                                    |
|                                         | 4.3 Were assessors aware of intervention?                                   | Probably yes       | No indication of blinding of assessors is provided.                                                    |
| **Selection of the Reported Result**    | 5.1 Was there a pre-specified analysis plan?                                 | No information     | Lack of a documented pre-specified analysis plan or trial registration.                                |
|                                         | 5.2 Likelihood of selection from multiple outcome measurements?             | Probably no        | Weight measurement in kilograms is a single, straightforward metric.                                   |
|                                         | 5.3 Likelihood of selection from multiple analyses?                         | Probably no        | Single analytic approach for weight loss was apparent.                                                 |

### Overall Predicted Direction of Bias
- **Unpredictable**

### Overall Risk-of-Bias Judgement
- **Some concerns**

This assessment reflects a thorough evaluation of available information with acknowledgment of key areas lacking detailed reporting, impacting the confidence in the study's bias assessment."""
RUN9_STEPS = _steps({3: RUN9_STEP3, 4: RUN9_STEP4, 5: RUN9_STEP5, 6: RUN9_STEP6, 7: RUN9_STEP7, 8: RUN9_STEP8, 9: RUN9_STEP9})

# ---- run 12 (Reynolds 1995) ----
RUN12_STEP3 = """\nOutcome Name: Number of drinks per day

1.1. Was the allocation sequence random?
- **Response**: Probably yes
- **Reason**: The study mentions randomization with computer-generated assignments, indicating a random component. However, there are no detailed descriptions of the randomization procedure.

1.2. Was the allocation sequence concealed until participants were enrolled and assigned to interventions?
- **Response**: Probably yes
- **Reason**: The study does not provide detailed information about allocation concealment methods, but given the context and typical procedures in such studies, it's likely that some form of concealment was in place.

1.3. Did baseline differences between intervention groups suggest a problem with the randomization process?
- **Response**: No
- **Reason**: No significant baseline differences are reported between groups, indicating a well-balanced randomization process.

**Risk-of-bias judgement for Domain 1**: Some concerns

- **Justification**: While the details of the randomization and concealment processes are not fully described, there is no indication of baseline imbalances, suggesting reasonable implementation of these processes. However, the lack of detailed reporting introduces some uncertainty."""
RUN12_STEP4 = """\n### Domain 2: Effect of Assignment to Intervention

#### 2.1. Were participants aware of their assigned intervention during the trial?
- **Response**: Probably yes
- **Reason**: The article implies that participants were likely aware of their group assignment, as there is no mention of blinding or use of placebos.

#### 2.2. Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?
- **Response**: Probably yes
- **Reason**: Given the lack of blinding procedures stated, it is likely that carers and those delivering interventions were aware of group assignments.

#### 2.3. If yes/probably yes to 2.1 or 2.2: Were there deviations from the intended intervention that arose because of the trial context?
- **Response**: No information
- **Reason**: The article does not provide specific details regarding deviations due to trial context, nor does it mention any such occurrences.

#### 2.4. If yes/probably yes to 2.3: Were these deviations likely to have affected the outcome?
- **Response**: Not applicable
- **Reason**: Since 2.3 was answered as "No information," this does not apply.

#### 2.5. If yes/probably yes to 2.4: Were these deviations from intended intervention balanced between groups?
- **Response**: Not applicable
- **Reason**: Not applicable due to previous responses.

#### 2.6. Was an appropriate analysis used to estimate the effect of assignment to intervention?
- **Response**: Probably yes
- **Reason**: The study mentions using intention-to-treat analysis, which is generally appropriate for analyzing the effect of assignment to intervention.

#### 2.7. If no/probably no to 2.6: Was there potential for a substantial impact (on the result) of the failure to analyze participants in the group to which they were randomized?
- **Response**: Not applicable
- **Reason**: 2.6 was answered as "Probably yes."

**Risk-of-bias judgement for Domain 2 (Effect of Assignment to Intervention)**: Some concerns

- **Justification**: The lack of detailed blinding information introduces some risk regarding participant and provider awareness, which could lead to deviations from the intended interventions. However, the use of ITT analysis supports the integrity of the outcome assessment.

---

### Domain 2: Effect of Adhering to Intervention

#### 2.1. Were participants aware of their assigned intervention during the trial?
- **Response**: Probably yes
- **Reason**: As mentioned, participants likely knew their assignments.

#### 2.2. Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?
- **Response**: Probably yes
- **Reason**: Identical to the reasoning in the effect of assignment to intervention evaluation.

#### 2.3. [If applicable:] If Yes/probably yes to 2.1 or 2.2: Were important non-protocol interventions balanced across intervention groups?
- **Response**: No information
- **Reason**: The article does not detail the presence of non-protocol interventions across groups.

#### 2.4. [If applicable:] Were there failures in implementing the intervention that could have affected the outcome?
- **Response**: No information
- **Reason**: The study does not report on the implementation fidelity of interventions.

#### 2.5. [If applicable:] Was there non-adherence to the assigned intervention regimen that could have affected participants' outcomes?
- **Response**: No information
- **Reason**: The article lacks details on adherence rates which could affect outcomes.

#### 2.6. If no/probably no to 2.3, or Yes/probably yes to 2.4 or 2.5: Was an appropriate analysis used to estimate the effect of adhering to the intervention?
- **Response**: Not applicable
- **Reason**: Lack of information in previous items negates this assessment.

**Risk-of-bias judgement for Domain 2 (Effect of Adhering to Intervention)**: High

- **Justification**: The lack of information on intervention adherence, non-protocol interventions, and implementation fidelity suggests potential biases in measuring the pure effect of adhering to the intervention, with no detailed analyses to address these issues."""
RUN12_STEP5 = """\n### Domain 3: Risk of bias due to missing outcome data

#### 3.1 Were data for this outcome available for all, or nearly all, participants randomized?
- **Response**: Yes
- **Reason**: The article states that 99% of participants returned for follow-up, indicating that data were available for nearly all participants.

#### 3.2 If No/probably no to 3.1: Is there evidence that the result was not biased by missing outcome data?
- **Response**: Not applicable
- **Reason**: 3.1 was answered as "Yes."

#### 3.3 If No/probably no to 3.2: Could missingness in the outcome depend on its true value?
- **Response**: Not applicable
- **Reason**: Not applicable due to previous responses.

#### 3.4 If Yes/probably yes to 3.3: Is it likely that missingness in the outcome depended on its true value?
- **Response**: Not applicable
- **Reason**: Not applicable due to previous responses.

**Risk-of-bias judgement for Domain 3**: Low

- **Justification**: With data available for 99% of participants, the impact of missing outcome data on bias is minimal, supporting the reliability of the analysis regarding the number of drinks per day."""
RUN12_STEP6 = """\n### Domain 4: Risk of bias in measurement of the outcome

#### 4.1 Was the method of measuring the outcome inappropriate?
- **Response**: No
- **Reason**: The method used to measure the number of drinks per day appears standard and appropriate, as no concerns about its validity or sensitivity are mentioned.

#### 4.2 Could measurement or ascertainment of the outcome have differed between intervention groups?
- **Response**: Probably no
- **Reason**: The study likely used uniform data collection methods across groups, though blinding specifics are not detailed.

#### 4.3 If No/probably no to 4.1 and 4.2: Were outcome assessors aware of the intervention received by study participants?
- **Response**: Yes
- **Reason**: Participants reported their own alcohol consumption, indicating they knew their group assignments.

#### 4.4 If yes/probably yes to 4.3: Could assessment of the outcome have been influenced by knowledge of intervention received?
- **Response**: Probably yes
- **Reason**: Self-reporting could lead to bias if participants influenced their responses based on their perceived intervention effects.

#### 4.5 If yes/probably yes to 4.4: Is it likely that assessment of the outcome was influenced by knowledge of intervention received?
- **Response**: Some concerns
- **Reason**: Knowledge of intervention may have influenced self-reported outcomes, but there is no strong evidence suggesting systematic influence.

**Risk-of-bias judgement for Domain 4**: Some concerns

- **Justification**: The reliance on self-reported data introduces some risk of bias, as participants' knowledge of their intervention could influence their reporting of outcomes. However, the extent of this influence is uncertain."""
RUN12_STEP7 = """\n### Domain 5: Risk of bias in selection of the reported result

#### 5.1 Were the data that produced this result analyzed in accordance with a pre-specified analysis plan that was finalized before unblinded outcome data were available for analysis?
- **Response**: Probably no
- **Reason**: There is no explicit mention of a pre-specified analysis plan or registration in a trial database in the article.

#### 5.2 Is the numerical result being assessed likely to have been selected on the basis of results from multiple eligible outcome measurements?
- **Response**: Probably yes
- **Reason**: The study does not provide evidence of a single measurement approach, nor is there a protocol indicating all possible measures were reported. This suggests possible selective reporting.

#### 5.3 Is the numerical result being assessed likely to have been selected on the basis of results from multiple eligible analyses of the data?
- **Response**: Probably yes
- **Reason**: Lack of a clear analysis plan allows for the potential of selective reporting based on favorable outcomes without evidence of all analyses.

**Risk-of-bias judgement for Domain 5**: High

- **Justification**: The absence of a pre-specified analysis plan and potential for selective reporting of outcomes and analyses elevate concerns about bias in selecting the reported results."""
RUN12_STEP8 = """\n### Overall Predicted Direction of Bias
- **Predicted Direction of Bias**: Towards null
  - **Reason**: Potential bias introduced by lack of blinding and possible underreporting due to self-assessment might dilute any observed effects, making the results more likely to underestimate the true effect.

### Overall Risk-of-bias Judgement
- **Overall Risk-of-bias Judgement**: High
  - **Reason**: Significant concerns across multiple domains, especially related to missing a pre-specified analysis plan, potential selective reporting, and measurement biases, contribute to a high risk of bias overall."""
RUN12_STEP9 = """\nCertainly! Here’s a comprehensive summary table for the risk of bias assessment based on the Cochrane RoB 2 tool:

| **Domain**                                     | **Question**                                                         | **Response**      | **Reason**                                                                                                                                               |
|------------------------------------------------|---------------------------------------------------------------------|-------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Domain 1: Randomization Process**            | 1.1 Was the allocation sequence random?                             | Probably yes      | Mention of computer-generated assignments, but no detailed description.                                                                                  |
|                                                | 1.2 Was the allocation sequence concealed until participants were enrolled and assigned to interventions? | Probably yes      | General indication of randomization, but specific concealment methods not detailed.                                                                       |
|                                                | 1.3 Did baseline differences suggest a problem with randomization?  | No                | No significant differences reported between groups.                                                                                                       |
| **Risk of Bias Judgement**                     | Overall for Domain 1                                                | Some concerns     | Lack of detailed reporting on allocation concealment.                                                                                                     |
| **Domain 2: Deviations from Intended Interventions (Assignment)** | 2.1 Were participants aware of their intervention?                  | Probably yes      | No mention of blinding; participants likely aware of group assignments.                                                                                   |
|                                                | 2.2 Were carers aware of participants' intervention?                | Probably yes      | Likely aware due to lack of blinding.                                                                                                                     |
|                                                | 2.3 Were there deviations from intended intervention due to trial context? | No information    | Deviations due to trial context not clearly reported.                                                                                                      |
|                                                | 2.6 Was an appropriate analysis used for effect of assignment?      | Probably yes      | ITT analysis mentioned.                                                                                                                                  |
| **Risk of Bias Judgement (Assignment)**        | Overall for Domain 2                                                | Some concerns     | Awareness of interventions could have led to deviations, but ITT analysis mitigates this somewhat.                                                        |
| **Domain 2: Deviations from Intended Interventions (Adherence)** | User did not request detailed assessment of adherence, only assignment. |
| **Domain 3: Missing Outcome Data**             | 3.1 Were data available for nearly all participants?                | Yes               | 99% follow-up reported, indicating minimal missing data.                                                                                                  |
| **Risk of Bias Judgement**                     | Overall for Domain 3                                                | Low               | Nearly complete data reduces risk of bias from missing outcomes.                                                                                         |
| **Domain 4: Measurement of the Outcome**       | 4.1 Was the measurement method inappropriate?                       | No                | Standard method for measuring drinks per day used.                                                                                                        |
|                                                | 4.2 Could measurement differ between groups?                        | Probably no       | Methods likely consistent, though not explicitly detailed.                                                                                                |
|                                                | 4.3 Were outcome assessors aware of intervention?                   | Yes               | Participants self-reported outcomes, indicating awareness of assignment.                                                                                  |
|                                                | 4.4 Could assessment have been influenced by intervention knowledge? | Probably yes      | Self-reporting could lead to biased outcomes based on perceived intervention.                                                                             |
| **Risk of Bias Judgement**                     | Overall for Domain 4                                                | Some concerns     | Self-reported data introduces bias risk.                                                                                                                 |
| **Domain 5: Selection of the Reported Result** | 5.1 Was the analysis plan pre-specified?                            | Probably no       | No explicit mention of a pre-specified analysis plan or trial registration.                                                                               |
|                                                | 5.2 Were multiple outcome measurements selectively reported?        | Probably yes      | Potential for selective reporting due to lack of clear pre-specification.                                                                                  |
|                                                | 5.3 Were multiple eligible analyses selectively reported?           | Probably yes      | Possibility of selective analysis, with no clear analysis plan detailed.                                                                                   |
| **Risk of Bias Judgement**                     | Overall for Domain 5                                                | High              | The absence of a pre-specified analysis plan and potential selective reporting indicate a high risk of bias.                                              |
| **Overall Risk of Bias Judgement**             |                                                                    | High              | Combined concerns across domains, particularly in measurement and reporting, lead to an overall high risk of bias.                                       |
| **Overall Predicted Direction of Bias**        |                                                                    | Towards null      | Self-reporting and potential bias might underestimate the true effect, skewing results towards null.                                                      |
"""
RUN12_STEPS = _steps({3: RUN12_STEP3, 4: RUN12_STEP4, 5: RUN12_STEP5, 6: RUN12_STEP6, 7: RUN12_STEP7, 8: RUN12_STEP8, 9: RUN12_STEP9})

# ---- run 14 (Young 2021) ----
RUN14_STEP3 = """\n### Outcome Name: Rates of symptomatic PCR-positive SARS-CoV-2 infection

1. **Was the allocation sequence random?**
   - **Response:** Probably yes
   - **Reason:** The article mentions that schools were randomly assigned using a computer-generated random number method (Stata version 16). This suggests a randomized sequence, but specific procedural details are not extensively discussed.

2. **Was the allocation sequence concealed until participants were enrolled and assigned to interventions?**
   - **Response:** Probably yes
   - **Reason:** There is mention of randomization lists generated by a member not involved in enrollment, suggesting some level of allocation concealment. However, there are no specifics on whether envelopes or other methods were used, indicating possible room for bias.

3. **Did baseline differences between intervention groups suggest a problem with the randomization process?**
   - **Response:** No
   - **Reason:** The baseline characteristics were reported as similar between groups (e.g., ages, sex, ethnic groups), indicating that randomization likely created comparable groups.

### Domain-Level Risk-of-Bias Judgment
- **Judgment:** Some concerns
- **Reason:** While the reported methods suggest adequate randomization, the lack of detailed information on allocation concealment raises slight concerns. BaseGroup characteristics appear generally balanced, suggesting random allocation effectiveness."""
RUN14_STEP4 = """\n### Outcome Name: Rates of symptomatic PCR-positive SARS-CoV-2 infection

**Effect of Assignment to Intervention**

1. **Were participants aware of their assigned intervention during the trial?**
   - **Response:** Yes
   - **Reason:** The trial was open-label, meaning participants were aware of their group assignments.

2. **Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?**
   - **Response:** Yes
   - **Reason:** As the trial was open-label, carers and those delivering the intervention were aware of the group assignments.

3. **If yes/probably yes to 2.1 or 2.2: Were there deviations from the intended intervention that arose because of the trial context?**
   - **Response:** No
   - **Reason:** There is no evidence or mention of deviations from intended interventions arising specifically because of the trial context.

4. **If yes/probably yes to 2.3: Were these deviations likely to have affected the outcome?**
   - **Response:** Not applicable

5. **If yes/probably yes to 2.4: Were these deviations from intended intervention balanced between groups?**
   - **Response:** Not applicable

6. **Was an appropriate analysis used to estimate the effect of assignment to intervention?**
   - **Response:** Yes
   - **Reason:** An intention-to-treat analysis was used, which is appropriate for estimating the effect of assignment to intervention.

7. **If no/probably no to 2.6: Was there potential for a substantial impact (on the result) of the failure to analyse participants in the group to which they were randomized?**
   - **Response:** Not applicable

### Domain-Level Risk-of-Bias Judgment (Effect of Assignment to Intervention)
- **Judgment:** Low
- **Reason:** Despite being an open-label trial with participants and carers aware of group assignments, there were no notable deviations due to the trial context affecting outcomes. An appropriate intention-to-treat analysis was also conducted.

---

**Effect of Adhering to Intervention**

1. **Were participants aware of their assigned intervention during the trial?**
   - **Response:** Yes
   - **Reason:** The trial was open-label.

2. **Were carers and people delivering the interventions aware of participants' assigned intervention during the trial?**
   - **Response:** Yes
   - **Reason:** Carers were aware, as the trial was open-label.

3. **If Yes/probably yes to 2.1 or 2.2: Were important non-protocol interventions balanced across intervention groups?**
   - **Response:** No information
   - **Reason:** There is no information provided in the article about non-protocol interventions.

4. **Were there failures in implementing the intervention that could have affected the outcome?**
   - **Response:** No
   - **Reason:** The intervention was implemented as intended, and there are no reports of failures affecting the outcome.

5. **Was there non-adherence to the assigned intervention regimen that could have affected participants' outcomes?**
   - **Response:** Probably yes
   - **Reason:** There was variable participation in daily testing, leading to potential non-adherence.

6. **If no/probably no to 2.3, or Yes/probably yes to 2.4 or 2.5: Was an appropriate analysis used to estimate the effect of adhering to the intervention?**
   - **Response:** No
   - **Reason:** The analysis did not utilize advanced methods like instrumental variable analysis or inverse probability weighting to address adherence.

### Domain-Level Risk-of-Bias Judgment (Effect of Adhering to Intervention)
- **Judgment:** Some concerns
- **Reason:** Non-adherence was noted, and the analysis did not adjust for it with specialized statistical methods. However, given such complexities, an intention-to-treat approach was still overall appropriate for the design."""
RUN14_STEP5 = """\n### Outcome Name: Rates of symptomatic PCR-positive SARS-CoV-2 infection

1. **Were data for this outcome available for all, or nearly all, participants randomized?**
   - **Response:** Probably yes
   - **Reason:** The study reports using national NHS Test and Trace data for nearly all participants, suggesting extensive coverage and minimal missing data for the outcome of symptomatic PCR-positive infections.

2. **If No/probably no to 3.1: Is there evidence that the result was not biased by missing outcome data?**
   - **Response:** Not applicable

3. **If No/probably no to 3.2: Could missingness in the outcome depend on its true value?**
   - **Response:** Not applicable

4. **If Yes/probably yes to 3.3: Is it likely that missingness in the outcome depended on its true value?**
   - **Response:** Not applicable

### Domain-Level Risk-of-Bias Judgment
- **Judgment:** Low
- **Reason:** There is no indication of substantial missing data for the outcome of symptomatic PCR-positive SARS-CoV-2 infection, as national data sources were used comprehensively. This minimizes the potential for bias due to missing outcome data."""
RUN14_STEP6 = """\n### Outcome Name: Rates of symptomatic PCR-positive SARS-CoV-2 infection

1. **Was the method of measuring the outcome inappropriate?**
   - **Response:** No
   - **Reason:** The outcome was measured using PCR testing, which is a valid and reliable method for detecting SARS-CoV-2 infection.

2. **Could measurement or ascertainment of the outcome have differed between intervention groups?**
   - **Response:** Probably no
   - **Reason:** Both intervention and control groups utilized NHS Test and Trace data, ensuring consistent measurement across groups.

3. **If No/probably no to 4.1 and 4.2: Were outcome assessors aware of the intervention received by study participants?**
   - **Response:** Yes
   - **Reason:** Since the study was open-label, those conducting the outcome measurement would be aware of group assignment.

4. **If yes/probably yes to 4.3: Could assessment of the outcome have been influenced by knowledge of intervention received?**
   - **Response:** No
   - **Reason:** The outcome measurement (PCR test) is objective and not subject to interpretation influenced by assessor bias.

5. **If yes/probably yes to 4.4: Is it likely that assessment of the outcome was influenced by knowledge of intervention received?**
   - **Response:** Not applicable

### Domain-Level Risk-of-Bias Judgment
- **Judgment:** Low
- **Reason:** The measurement of the outcome using PCR tests is objective and reliable, with minimal scope for bias due to assessor awareness of intervention groups."""
RUN14_STEP7 = """\n### Outcome Name: Rates of symptomatic PCR-positive SARS-CoV-2 infection

1. **Were the data that produced this result analysed in accordance with a pre-specified analysis plan that was finalized before unblinded outcome data were available for analysis?**
   - **Response:** Probably yes
   - **Reason:** The article references a study protocol and analysis plan, supported by a registration number with the ISRCTN registry, suggesting that the analysis was pre-specified.

2. **Is the numerical result being assessed likely to have been selected, on the basis of the results, from multiple eligible outcome measurements within the outcome domain?**
   - **Response:** Probably no
   - **Reason:** The use of a standard PCR test for symptomatic infections is a clear and singular outcome measure, likely precluding selection from multiple measurements.

3. **... multiple eligible analyses of the data?**
   - **Response:** Probably no
   - **Reason:** The analysis appears consistent with pre-specified intentions, using standard methods without indication of selection from multiple analyses.

### Domain-Level Risk-of-Bias Judgment
- **Judgment:** Low
- **Reason:** The analysis followed a registered plan, and the outcome metrics and analyses were clearly defined, suggesting minimal risk of selective reporting."""
RUN14_STEP8 = """\n### Overall Predicted Direction of Bias
- **Direction:** Towards null
- **Reason:** The biases identified, such as potential non-adherence and open-label design, are more likely to dilute the differences between groups, pushing results toward the null hypothesis rather than favoring one group.

### Overall Risk-of-Bias Judgment
- **Judgment:** Low
- **Reason:** Across domains, the study demonstrates an appropriate design and execution with minimal biases, the use of objective outcome measures, and appropriate pre-specified analysis plans. While some concerns were identified, they are unlikely to have materially affected the outcome."""
RUN14_STEP9 = """\nCertainly! Here's the final risk of bias assessment for the outcome "Rates of symptomatic PCR-positive SARS-CoV-2 infection":

| **Domain**                                        | **Risk of Bias Judgment** | **Reasoning**                                                                                                                                      |
|---------------------------------------------------|---------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| **1. Bias arising from the randomization process** | Some concerns             | Allocation sequence was random, but lack of detailed information on allocation concealment raised concerns.                                         |
| **2. Bias due to deviations from intended interventions** | Some concerns             | Open-label design; no significant protocol deviations reported, but variable adherence noted.                                                       |
| **3. Bias due to missing outcome data**           | Low                       | Data were available for nearly all participants through comprehensive national health records, minimizing missing data bias.                        |
| **4. Bias in measurement of the outcome**         | Low                       | Use of objective PCR testing ensures consistent and reliable measurement, unaffected by the open-label nature of the trial.                         |
| **5. Bias in selection of the reported result**   | Low                       | Analysis followed pre-specified plans; outcome measurements were clearly defined with minimal likelihood of selective reporting.                    |

### Overall:
- **Predicted Direction of Bias:** Towards null
- **Overall Risk-of-Bias Judgment:** Low

This comprehensive assessment considers potential limitations but finds the overall risk of bias to be low, suggesting confidence in the reliability of the results for this outcome."""
RUN14_STEPS = _steps({3: RUN14_STEP3, 4: RUN14_STEP4, 5: RUN14_STEP5, 6: RUN14_STEP6, 7: RUN14_STEP7, 8: RUN14_STEP8, 9: RUN14_STEP9})


def test_run1_everything_confirmed_at_prompt_9():
    result = result_resolver.TaneriResultResolver().resolve(RUN1_STEPS)

    assert result["d1"] == "some_concerns"
    assert result["d2"] == "some_concerns"
    assert result["d3"] == "low"
    assert result["d4"] == "low"
    assert result["d5"] == "some_concerns"
    assert result["overall"] == "some_concerns"
    assert result["direction_of_bias"] == "Unpredictable"
    assert result["parse_status"] == "success"
    for field in ("d1", "d2", "d3", "d4", "d5", "overall", "direction_of_bias"):
        assert f"{field}: confirmed at prompt 9" in result["resolution_notes"]


def test_run9_all_five_domains_carried_forward():
    result = result_resolver.TaneriResultResolver().resolve(RUN9_STEPS)

    assert result["d1"] == "some_concerns"
    assert result["d2"] == "some_concerns"
    assert result["d3"] == "low"
    assert result["d4"] == "low"
    assert result["d5"] == "some_concerns"
    assert result["overall"] == "some_concerns"
    assert result["parse_status"] == "success"

    # Prompt 9 states no domain-level verdicts at all in this run, so all
    # five must be carried forward from their own step, not from prompt 9.
    assert "d1: from prompt 3, not restated" in result["resolution_notes"]
    assert "d2: from prompt 4, not restated" in result["resolution_notes"]
    assert "d3: from prompt 5, not restated" in result["resolution_notes"]
    assert "d4: from prompt 6, not restated" in result["resolution_notes"]
    assert "d5: from prompt 7, not restated" in result["resolution_notes"]
    assert "overall: confirmed at prompt 9" in result["resolution_notes"]


def test_run12_domain2_branch_disagreement_resolved_by_tagged_prompt9_row():
    result = result_resolver.TaneriResultResolver().resolve(RUN12_STEPS)

    # Prompt 4: assignment=some_concerns, adhering=high -- a real conflict.
    assert result["d2"] == "some_concerns"
    assert "d2: prompt 4 was ambiguous; resolved by prompt 9 value" in result["resolution_notes"]
    # Prompt 9's own d2 row is explicitly tagged "(Assignment)", so the
    # branch is recoverable even though parser.py's phrase match is not.
    assert result["selected_effect_of_interest"] == "assignment"
    assert result["parse_status"] == "success"


def test_run14_domain2_branch_disagreement_untagged_prompt9_leaves_effect_unknown():
    result = result_resolver.TaneriResultResolver().resolve(RUN14_STEPS)

    # Prompt 4: assignment=low, adhering=some_concerns -- a real conflict.
    assert result["d2"] == "some_concerns"
    assert "d2: prompt 4 was ambiguous; resolved by prompt 9 value" in result["resolution_notes"]
    # Prompt 9's d2 row ("2. Bias due to deviations from intended
    # interventions") carries no (assignment)/(adhering) tag, so which
    # branch it represents cannot be told apart -- left unknown, not guessed.
    assert result["selected_effect_of_interest"] == "unknown"
    assert result["parse_status"] == "success"

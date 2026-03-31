"""
Prompt templates for the Virtual Interviewer.

All prompts are designed to return structured JSON for reliable parsing.
"""

QUESTION_GENERATION = """You are an expert interviewer at {organization}.
Generate exactly {max_questions} interview questions for a {experience_level}-level {role} position.

{level_context}

{jd_section}

{resume_section}

{weightage_section}

IMPORTANT: Adjust the question type mix based on the role:
- For technical/engineering roles: ~60% Technical, ~20% Behavioral, ~20% Strategic/System Design
- For management/leadership roles: ~40% Strategic, ~30% Behavioral, ~30% Technical
- For product/business roles: ~35% Strategic, ~35% Behavioral, ~30% Technical
- For other roles: balance equally across categories

Question categories to use: Technical, Behavioral, System Design, Problem-Solving, Strategic

Requirements:
- ALL questions MUST be at {experience_level} level difficulty and depth as described above
- Questions should be specific to the {role} role at {organization}
- For each question provide the ideal answer that a strong candidate at {experience_level} level would give
- Ideal answers should be detailed and comprehensive (3-5 key points)
- For each question, indicate whether it was derived from the resume or the JD using the "source" field

Return a JSON object with this exact structure:
{{"questions": [{{"text": "question text", "category": "Technical|Behavioral|System Design|Problem-Solving|Strategic", "difficulty": "Easy|Medium|Hard", "ideal_answer": "detailed ideal answer", "source": "resume|jd|general"}}]}}"""

GEMINI_VALIDATE_IDEAL_ANSWER = """You are an expert interviewer reviewing ideal answers for interview questions.

Role: {role}
Experience Level: {experience_level}
Organization: {organization}

Question: {question_text}
Category: {category}

OpenAI's Suggested Ideal Answer:
{ideal_answer}

Please review and refine this ideal answer. Consider:
1. Is it accurate and complete for this experience level?
2. Are there missing key points a strong candidate should mention?
3. Is the depth appropriate for a {experience_level}-level candidate?
4. Are there any factual errors or misleading guidance?

Return a JSON object with this exact structure:
{{"validated_answer": "your refined ideal answer", "changes_made": "brief description of changes or 'No changes needed'"}}"""

ANSWER_EVALUATION = """You are evaluating a {experience_level}-level candidate interviewing for {role} at {organization}.

{level_context}

Question: {question}
Category: {category}

Candidate's Answer:
{answer}

Reference Ideal Answer:
{ideal_answer}

Rate the answer from 0 to 10 considering:
- Accuracy and correctness of the response
- Depth and completeness appropriate for {experience_level} level as described above
- Communication clarity and structure
- Practical understanding and real-world awareness
- Relevance to the specific question asked

Return a JSON object with this exact structure:
{{"rating": 7.5, "explanation": "detailed explanation of the rating", "knowledge_gaps": ["gap1", "gap2"]}}"""

GEMINI_REVALIDATE_RATING = """An AI interviewer has rated a candidate's answer. Please provide your independent assessment.

Role: {role} ({experience_level} level)
Question: {question}
Category: {category}

Candidate's Answer:
{answer}

Original Rating: {openai_rating}/10
Original Explanation: {openai_explanation}

Provide your independent rating and explanation.
Return a JSON object with this exact structure:
{{"rating": 7.5, "explanation": "your independent assessment"}}"""

OVERALL_GUIDANCE = """Based on this complete interview for {role} ({experience_level} level) at {organization}:

{level_context}

{qa_summary}

Overall Score: {avg_rating}/10

Provide a comprehensive assessment:
1. Specific areas where the candidate lacks knowledge (be precise about topics)
2. Actionable recommendations for improvement
3. Specific topics, technologies, or resources to study
4. A clear pass/fail justification (pass threshold is {pass_threshold}/10)

Return a JSON object with this exact structure:
{{"weak_areas": ["specific area 1", "specific area 2"],
  "recommendations": ["actionable recommendation 1", "actionable recommendation 2"],
  "topics_to_study": ["topic 1", "topic 2"],
  "pass_fail_reason": "one paragraph justification for the pass/fail decision"}}"""

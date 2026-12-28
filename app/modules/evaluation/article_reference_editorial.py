"""Reference practice plans for the four new editorial guides.

All example clauses are synthetic fixtures, not human-calibrated judgments.
Existing reference plans and historical score keys remain unchanged.
"""
def register(plan, card):
    plan("tell-me-about-yourself",[
        card("Current professional context", "I am|I'm|currently", "student|developer|analyst|intern|graduate", "I am a data science student.", "Identify present work or academic context."),
        card("Relevant skill", "developing|learning|building|practise|practice", "Python|statistics|communication|analysis|programming", "I am developing my Python skills.", "Name a skill relevant to the role."),
        card("Concrete project", "completed|created|built|worked on", "course project|survey project|portfolio project|class assignment", "I completed a survey project.", "Name a genuine project or experience."),
        card("Personal action", "I cleaned|I tested|I prepared|I implemented", "dataset|records|report|script", "I cleaned the dataset.", "Say what you personally did."),
        card("Observed outcome", "reported|observed|submitted|verified", "findings|trends|deliverable|results|report", "I reported the findings.", "Give an outcome you can support."),
        card("Genuine interest", "interested in|enjoy|want to explore", "data analysis|support work|software development|reporting", "I enjoy data analysis.", "Describe an authentic work interest."),
        card("Role-specific connection", "role involves|position involves|internship involves|job includes", "reporting|customer support|data preparation|coding", "The internship involves reporting.", "Link interest to a real responsibility."),
        card("Realistic development goal", "want to learn|hope to develop|would like to build", "practical experience|domain knowledge|technical skills|professional skills", "I want to learn practical skills and build practical experience.", "State a realistic next goal."),
    ],[
        ("Introduce yourself for your chosen role. What is your current background and relevant skill?", 0, 1),
        ("What project best demonstrates that skill, and what did you personally do?", 2, 3),
        ("Why does this type of role fit your interests and which responsibility appeals to you?", 5, 6),
        ("What was your role in a particular project, and what action did you take?", 0, 3),
        ("What did your project produce, and what did you learn about your own interests?", 4, 5),
        ("Which responsibility appeals to you and what would you like to develop?", 6, 7),
        ("What experience supports your relevant skill and what is your next development goal?", 2, 7),
    ],[
        (("Could you name your present context and one concrete project?", 0, 2), ("Which skill have you been developing and where did you apply it?", 1, 3)),
        (("What action was yours, and what result did you observe?", 3, 4), ("What did you learn from that project about your interests?", 2, 5)),
        (("Which responsibility in the role is relevant, and what would you like to learn?", 6, 7), ("Can you connect that interest to a project you have completed?", 5, 2)),
        (("What is your background and one skill you are developing?", 0, 1), ("What action did you take and what outcome can you support?", 3, 4)),
        (("Could you clarify the observed result and the role responsibility?", 4, 6), ("What genuine interest does this experience reveal and what skill will you build?", 5, 7)),
    ])
    plan("why-this-role",[
        card("Specific job research", "job description lists|posting mentions|description includes", "customer support|reporting|data preparation|software development", "The job description lists customer support.", "Name a responsibility from the vacancy."),
        card("Accurate employer detail", "official site|company website|employer site", "product|customers|service|mission", "The official site describes the product.", "Use a verified employer detail."),
        card("Genuine role interest", "I enjoy|I'm interested in|I am interested in", "solving problems|explaining findings|helping customers|building software", "I enjoy solving problems.", "Describe a genuine motivation."),
        card("Relevant experience", "I worked on|I completed|I volunteered at|I participated in", "help desk|class project|coursework|volunteer project", "I volunteered at a help desk.", "Describe a relevant experience."),
        card("Transferable action", "I asked|I compared|I documented|I investigated", "clarifying questions|issues|options|data", "I asked clarifying questions.", "Name a concrete transferable behavior."),
        card("Honest gap", "I have not used|I haven't used|I am new to|I'm new to", "ticket system|company tools|workflow|platform", "I am new to the ticket system.", "State a truthful knowledge gap."),
        card("Learning plan", "learn|study|practise|practice", "ticket workflow|product documentation|team process|technical tools", "I'd learn the ticket workflow.", "Describe a realistic learning plan."),
        card("Contribution", "I can bring|I'd bring|I could contribute|I would contribute", "problem solving|careful analysis|clear communication|customer care", "I can bring clear communication.", "Connect an actual skill to the job."),
    ],[
        ("Why are you interested in this role, and what responsibility did you find in the posting?", 2, 0),
        ("Which prior experience and specific action relate to the role?", 3, 4),
        ("What could you contribute, and what do you still need to learn?", 7, 6),
        ("Which accurate company detail and role responsibility informed your interest?", 1, 0),
        ("Which relevant experience supports the contribution you could make?", 3, 7),
        ("What knowledge gap would you acknowledge and what learning plan would you use?", 5, 6),
        ("What genuine interest and transferable action make the role suitable for you?", 2, 4),
    ],[
        (("Which responsibility from the posting links to your genuine interest?", 0, 2), ("What employer detail did you research and what does the job description say?", 1, 0)),
        (("What did you actually do in that experience?", 3, 4), ("How does that action support the contribution you could make?", 4, 7)),
        (("What gap remains and how would you address it?", 5, 6), ("What relevant experience supports the contribution you mentioned?", 3, 7)),
        (("Which employer detail did you verify and why does the work interest you?", 1, 2), ("Which job responsibility and skill would you connect to your experience?", 0, 7)),
        (("What specific action and genuine interest does your experience demonstrate?", 4, 2), ("What would you contribute while learning more about the workflow?", 7, 6)),
    ])
    plan("virtual-interview",[
        card("Microphone test", "test|record|check", "microphone|mic input|audio capture", "I would test the microphone.", "Verify real microphone capture."),
        card("Speaker playback", "play|listen to|test|check", "speaker playback|headphone audio|test audio", "I would test speaker playback.", "Verify that questions can be heard."),
        card("Camera framing", "check|adjust|position", "camera framing|camera height|lighting", "I would check camera framing.", "Check visibility and comfort."),
        card("Quiet environment", "choose|find|prepare", "quiet place|quiet room|private background", "I would choose a quiet room.", "Prepare a suitable private environment."),
        card("Short notes", "prepare|use|keep", "bullet points|short notes|talking points", "I would prepare bullet points.", "Use concise preparation notes."),
        card("Turn-taking", "wait|listen|let the interviewer finish", "finish speaking|question|before responding", "I would wait for the interviewer to finish speaking.", "Listen and allow the question to finish."),
        card("Communicate a failure", "tell|inform|notify|message", "interviewer|recruiter", "I would tell the interviewer about the connection failure.", "Communicate technical problems promptly."),
        card("Recovery plan", "reconnect|rejoin|use the agreed", "meeting link|backup contact|backup channel", "I would reconnect using the meeting link.", "Prepare a way to rejoin or contact the interviewer."),
    ],[
        ("How would you test audio before an online interview?", 0, 1),
        ("How would you prepare a comfortable camera and environment?", 2, 3),
        ("What would you do if your interview connection suddenly failed?", 6, 7),
        ("How would you use notes while keeping natural turn-taking?", 4, 5),
        ("What would you check if the interviewer cannot hear you, and how would you inform them?", 0, 6),
        ("How would you prepare your environment and ensure you hear the questions?", 3, 1),
        ("How would you listen naturally and recover if the call disconnects?", 5, 7),
    ],[
        (("How would you verify the microphone and hear a test sound?", 0, 1), ("What camera framing and environment would you check?", 2, 3)),
        (("What would you check about framing and your surroundings?", 2, 3), ("How would short notes help you keep listening?", 4, 5)),
        (("Who would you notify and how would you reconnect?", 6, 7), ("What microphone check and communication would help recover the call?", 0, 6)),
        (("Which notes would you keep and how would you avoid speaking over the interviewer?", 4, 5), ("How would you listen to playback and check that the mic works?", 1, 0)),
        (("What should you tell the interviewer and how would you rejoin?", 6, 7), ("How would you check the speaker and camera before returning?", 1, 2)),
    ])
    plan("questions-to-ask",[
        card("Success expectations", "ask|clarify|understand", "success looks like|successful performance|first three months", "I would ask what success looks like.", "Ask about expected performance."),
        card("Day-to-day work", "ask|learn|understand", "typical week|daily responsibilities|day-to-day work", "I would ask about the typical week.", "Clarify the practical work."),
        card("Team support", "ask|clarify|learn", "onboarding|support for new hires|training process", "I would ask about onboarding.", "Understand how new team members are supported."),
        card("Conversation detail", "you mentioned|interviewer mentioned|they mentioned", "reporting|handoffs|project|workflow", "You mentioned reporting earlier.", "Refer to a specific topic mentioned in the interview."),
        card("Tailored follow-up", "ask|clarify|explore", "who uses the reports|which decisions|how handoffs work|how review works", "I would ask who uses the reports.", "Use an informative follow-up."),
        card("Prioritize questions", "prioritize|ask first|choose first", "most important question|highest priority|main concern", "I would prioritize my most important question.", "Use available time for the most important question."),
        card("Hiring process", "ask|clarify|confirm", "next steps|next stage|hiring timeline", "I would ask about the next steps.", "Ask respectfully about the process."),
        card("Reflect afterward", "write down|record|note", "what I learned|remaining uncertainty|remaining question", "I would write down what I learned.", "Record information and unresolved questions."),
    ],[
        ("What would you ask to understand expectations and day-to-day work?", 0, 1),
        ("How would you ask a follow-up using something mentioned in the interview?", 3, 4),
        ("How would you prioritize questions and clarify the next steps?", 5, 6),
        ("What would you ask about the team's support and success expectations?", 2, 0),
        ("What detail from the conversation and typical work would you want to clarify?", 3, 1),
        ("How would you ask about team support and adapt a follow-up question?", 2, 4),
        ("What would you ask about the process and record afterward?", 6, 7),
    ],[
        (("How would you ask about successful performance and the team's support?", 0, 2), ("What should you learn about daily responsibilities and next steps?", 1, 6)),
        (("Which conversation detail would you reference and how would you follow up?", 3, 4), ("What question would you prioritize if time is short, and what detail prompted it?", 5, 3)),
        (("Which question comes first and how would you ask about the next stage?", 5, 6), ("What would you clarify about the process and record afterward?", 6, 7)),
        (("What would you ask about onboarding and success?", 2, 0), ("Which typical duties and support processes would you investigate?", 1, 2)),
        (("What did they mention and what informative follow-up would you ask?", 3, 4), ("How would you prioritize that question and record the answer?", 5, 7)),
    ])

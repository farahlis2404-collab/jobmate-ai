"""One render function per app page. streamlit_app.py registers these with st.navigation."""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from src.workflows.job_analysis_workflow import run_job_analysis
from src.workflows.application_memory_workflow import run_application_memory_query
from src.workflows.react_workflow import run_react_workflow
from src.workflows.resume_profile_workflow import run_resume_profile_workflow
from src.tools.profile_manager import parse_comma_list
from src.services.profiles import load_latest_profile, profile_history, profile_names, save_profile
from src.services.profile_export import EXPORT_ROOT, account_export_dir, export_profile_for_analysis
from src.services.user_library import list_saved_jobs, record_resume, save_job
from src.ui.owner_context import current_owner, owner_tracker_store
from src.ui.analysis_runs_view import render_previous_runs
from src.tools.owner_paths import owner_output_dir, owner_upload_dir
from src.tools.contact_details import CONTACT_KEY
from src.ui.profile_form import (
    CONTACT_WIDGET_KEYS,
    PROFILE_FORM_FLAG_KEY,
    SKILL_WIDGET_KEYS,
    apply_profile_to_form,
    profile_summary_markdown,
)
from src.ui.components import render_section_header
from src.ui.todays_actions_view import render_todays_actions
from src.ui.overview_view import OVERVIEW_ACTIVITY_LIMIT, render_headline_numbers, render_next_action, render_recent_activity
from src.tools.overview_stats import welcome_name
from src.ui.job_finder import remember_analysis, render_job_finder_inputs, render_job_finder_results
from src.ui.application_tracker_view import render_application_tracker
from src.ui.dashboard_view import render_dashboard
from src.ui.match_table import ranked_matches
from src.ui.insights_view import render_insights
from src.tools.application_tracker import ApplicationTracker
from src.utils.llm_client import llm_config_problem
from src.ui.llm_errors import show_failure
from src.ui.answer_format import clean_final_answer
from src.ui.auth_page import signed_in_email
from src.ui.agent_view import render_react_steps, render_reflection
from src.utils.demo_mode import can_upload_resume


def page_dashboard() -> None:
    owner = current_owner()
    profile = load_latest_profile(owner)
    store = owner_tracker_store()
    applications = ApplicationTracker(store).list_applications()

    name = welcome_name(profile, signed_in_email() or "")
    render_section_header("Overview", f"Welcome back, {name}. Here is where your job search stands.")
    render_next_action(applications, profile)
    render_headline_numbers(applications, profile, len(list_saved_jobs(owner)))
    render_todays_actions(applications, profile)
    st.divider()
    render_recent_activity(store.recent_events(limit=OVERVIEW_ACTIVITY_LIMIT))
    st.divider()
    render_dashboard(store)
    st.divider()
    render_insights(applications, owner_output_dir(owner))
    st.caption("Interview reminders and job recommendations are added in later phases.")


def page_job_finder() -> None:
    render_section_header("Find Jobs", "Analyze a job description against your candidate profile.")

    inputs = render_job_finder_inputs()

    analyze_col, clear_col, _spacer = st.columns([1, 1, 4])
    with analyze_col:
        analyze_clicked = st.button("Analyze Job", type="primary")
    with clear_col:
        if st.button("Start over"):
            st.session_state.pop("job_analysis_result", None)

    if analyze_clicked:
        if not inputs.jd_path:
            st.error("Paste a job description or enter a path before analyzing.")
        elif not inputs.use_mock_llm and llm_config_problem() is not None:
            st.error(f"{llm_config_problem()} Or turn on 'Use mock LLM'.")
        else:
            try:
                with st.spinner("Analyzing job..."):
                    st.session_state["job_analysis_result"] = run_job_analysis(
                        jd_path=inputs.jd_path,
                        profile_path=inputs.profile_path,
                        app_tracker_path=owner_tracker_store(),
                        output_dir=owner_output_dir(current_owner()),
                        owner_email=current_owner(),
                        use_mock_llm=inputs.use_mock_llm,
                        generate_cover_letter=inputs.generate_cover_letter,
                        generate_linkedin_message=inputs.generate_linkedin_message,
                        generate_resume_bullets=inputs.generate_resume_bullets,
                        save_application=inputs.save_application,
                        use_llm_matcher=inputs.use_llm_matcher,
                        use_llm_jd_parser=inputs.use_llm_jd_parser,
                        verbose=False,
                    )
                remember_analysis(st.session_state["job_analysis_result"], inputs.jd_path)
                st.success("Job analysis completed.")
            except Exception as e:
                show_failure("Job analysis failed.", e)

    if "job_analysis_result" in st.session_state:
        render_job_finder_results(st.session_state["job_analysis_result"], jd_path=inputs.jd_path)


def page_tracker() -> None:
    applications_tab, history_tab = st.tabs(["Applications", "History"])
    with applications_tab:
        render_application_tracker()
    with history_tab:
        render_history()


def render_history() -> None:
    st.caption("Past analyses and searchable application memory.")

    st.subheader("Matches from Job Finder")
    min_match = st.slider("Show jobs with a match of at least", 0, 100, 50, step=5, format="%d%%")
    saved = ApplicationTracker(owner_tracker_store()).list_applications()
    matches = ranked_matches(saved, min_match)
    if matches:
        st.dataframe(pd.DataFrame(matches), use_container_width=True, hide_index=True)
    elif saved:
        st.info("No saved job reaches this match level. Lower the slider to see more.")
    else:
        st.info("No saved analyses yet. Run an analysis in Job Finder with 'Save this application' ticked.")

    render_previous_runs(current_owner())

    render_insights(saved, owner_output_dir(current_owner()))

    st.divider()
    st.subheader("Ask a question")

    memory_query = st.text_input(
        "Ask a question over past applications",
        value="Which previous applications are most relevant to computer vision?",
    )

    top_k = st.number_input(
        "Top K",
        min_value=1,
        max_value=10,
        value=3,
    )

    use_mock_memory_llm = st.checkbox("Use mock LLM for memory answer", value=True)

    retrieval_mode = st.selectbox(
        "Retrieval mode",
        ["keyword", "embedding", "chroma"],
    )

    use_mock_embedding = st.checkbox(
        "Use mock embedding client",
        value=True,
    )

    app_tracker_path = owner_tracker_store()

    if st.button("Ask Memory"):
        try:
            with st.spinner("Querying application memory..."):
                result = run_application_memory_query(
                    query=memory_query,
                    top_k=top_k,
                    use_mock_llm=use_mock_memory_llm,
                    app_tracker_path=app_tracker_path,
                    retrieval_mode=retrieval_mode,
                    use_mock_embedding=use_mock_embedding,
                    verbose=False,
                )

            st.session_state["memory_result"] = result

        except Exception as e:
            show_failure("Application memory query failed.", e)

    if "memory_result" in st.session_state:
        result = st.session_state["memory_result"]
        st.subheader("Answer")
        st.write(result["answer"])

        st.subheader("Retrieved Applications")
        retrieved_results = result["retrieved_results"]

        if retrieved_results:
            st.dataframe(pd.DataFrame(retrieved_results), use_container_width=True)
        else:
            st.info("No relevant applications found.")


def page_profile() -> None:
    render_section_header("Resume Studio", "Build your candidate profile from a resume or manual input.")

    if "profile_projects" not in st.session_state:
        st.session_state["profile_projects"] = [
            {
                "name": "AI Job Application Assistant",
                "description": "Built an AI-powered job application assistant with JD parsing, hybrid profile matching, LLM material generation, application tracking, and embedding-based RAG memory.",
                "keywords": "LLM, RAG, Streamlit, Python, OpenAI, agentic workflow",
            }
        ]

    if "profile_education" not in st.session_state:
        st.session_state["profile_education"] = [
            {
                "school": "Example University",
                "degree": "M.S. in Example Engineering",
                "details": "Graduate student focusing on machine learning, computer vision, and AI systems.",
            }
        ]

    if st.session_state.pop("resume_profile_just_generated", False):
        st.success("Resume profile generated and saved profile list refreshed.")

    if st.session_state.pop(PROFILE_FORM_FLAG_KEY, False):
        st.info("Form filled from the parsed resume. Check the details below, then click Save Profile.")

    st.subheader("Build Profile from Resume")
    upload_locked = not can_upload_resume(signed_in_email())
    if upload_locked:
        st.caption("Resume upload is for the owner account only. Build a profile from input below.")

    uploaded_resume = st.file_uploader(
        "Upload resume",
        type=["pdf", "docx"],
        disabled=upload_locked,
    )

    resume_profile_name = st.text_input(
        "Output profile name",
        value="resume_profile_from_input",
    )

    use_mock_resume_llm = st.checkbox(
        "Use mock LLM for resume parsing",
        value=True,
    )

    safe_profile_name = resume_profile_name.strip().replace(" ", "_")

    if not safe_profile_name:
        safe_profile_name = "resume_profile"

    if not safe_profile_name.endswith(".json"):
        safe_profile_name += ".json"

    profile_owner = current_owner()

    if st.button("Parse Resume", disabled=upload_locked):
        try:
            if uploaded_resume is None:
                st.error("Please upload a resume file first.")
            else:
                with st.spinner("Parsing resume..."):
                    # save file
                    resume_upload_dir = owner_upload_dir(profile_owner, "resumes")
                    resume_upload_dir.mkdir(parents=True, exist_ok=True)

                    resume_path = resume_upload_dir / uploaded_resume.name
                    resume_path.write_bytes(uploaded_resume.getbuffer())
                    # call workflow. The account's export folder is created only here, never on render.
                    output_profile_path = str(account_export_dir(profile_owner, root=EXPORT_ROOT) / safe_profile_name)
                    Path(output_profile_path).parent.mkdir(parents=True, exist_ok=True)
                    parsed_resume = run_resume_profile_workflow(
                        resume_path=str(resume_path),
                        output_profile_path=output_profile_path,
                        use_mock_llm=use_mock_resume_llm,
                        allow_paid_llm=not upload_locked,
                    )

                    # save session_state
                    st.session_state["resume_profile_result"] = parsed_resume
                    save_profile(profile_owner, resume_profile_name, parsed_resume["profile"])
                    record_resume(profile_owner, uploaded_resume.name, str(resume_path))
                    apply_profile_to_form(st.session_state, parsed_resume["profile"])

                    st.session_state["resume_profile_just_generated"] = True
                    st.session_state["latest_profile_name"] = resume_profile_name
                    st.rerun()

                st.success("Resume profile generated.")
        except Exception as e:
            show_failure("Resume parsing failed.", e)

    if "resume_profile_result" in st.session_state:
        result = st.session_state["resume_profile_result"]

        st.subheader("Parsed Resume Profile")
        st.write(f"Saved to your account as '{resume_profile_name}'.")
        st.markdown(profile_summary_markdown(result.get("profile", {})))
        st.download_button(
            "Download profile (JSON)",
            data=json.dumps(result.get("profile", {}), indent=2, ensure_ascii=False),
            file_name=f"{safe_profile_name}",
            mime="application/json",
            key="download_resume_profile",
        )

        with st.expander("Profile history"):
            versions = profile_history(profile_owner, resume_profile_name)
            if not versions:
                st.write("No earlier versions yet.")
            for version in versions:
                st.write(f"Saved {version['created_at']}")

        with st.expander("Resume Text Preview"):
            st.text(result.get("resume_text_preview", ""))

    st.divider()

    st.subheader("Build Profile from Input")

    profile_name = st.text_input("Profile name", value="default_profile")

    st.subheader("Your details")
    st.caption("Used in the header of cover letters and the match report.")
    for contact_key in CONTACT_WIDGET_KEYS.values():
        st.session_state.setdefault(contact_key, "")

    contact_name = st.text_input("Full name", key=CONTACT_WIDGET_KEYS["name"])
    contact_email = st.text_input("Email", key=CONTACT_WIDGET_KEYS["email"])
    contact_phone = st.text_input("Phone", key=CONTACT_WIDGET_KEYS["phone"])

    st.subheader("Education")

    if st.button("Add Education"):
        st.session_state["profile_education"].append({
            "degree": "",
            "school": "",
            "focus": "",
        })

    for i, edu in enumerate(st.session_state["profile_education"]):
        with st.expander(f"Education #{i + 1}", expanded=True):
            st.session_state.setdefault(f"edu_degree_{i}", edu.get("degree", ""))
            st.session_state.setdefault(f"edu_school_{i}", edu.get("school", ""))
            st.session_state.setdefault(f"edu_focus_{i}", edu.get("focus", ""))

            edu["degree"] = st.text_input("Degree", key=f"edu_degree_{i}")

            edu["school"] = st.text_input("School", key=f"edu_school_{i}")

            edu["focus"] = st.text_input(
                "Focus areas",
                key=f"edu_focus_{i}",
                help="Comma-separated, e.g. Machine Learning, Computer Vision, Robotics",
            )

    st.subheader("Skills")

    skill_defaults = {
        SKILL_WIDGET_KEYS["programming"]: "Python, C++",
        SKILL_WIDGET_KEYS["ml_skills"]: "Machine Learning, Deep Learning, Computer Vision, LLM, Robotics",
        SKILL_WIDGET_KEYS["tools"]: "PyTorch, OpenCV, Streamlit, FastAPI, Git, Docker",
        SKILL_WIDGET_KEYS["domains"]: "Computer Vision, AI Agents, Robotics",
        SKILL_WIDGET_KEYS["others"]: "N/A",
    }
    for skill_key, skill_default in skill_defaults.items():
        st.session_state.setdefault(skill_key, skill_default)

    programming = st.text_input("Programming languages", key=SKILL_WIDGET_KEYS["programming"])

    ml_skills = st.text_input("ML / AI skills", key=SKILL_WIDGET_KEYS["ml_skills"])

    tools = st.text_input("Tools", key=SKILL_WIDGET_KEYS["tools"])

    domains = st.text_input("Domains", key=SKILL_WIDGET_KEYS["domains"])

    others = st.text_input("Other skills you hope to provide", key=SKILL_WIDGET_KEYS["others"])

    st.subheader("Projects")

    if st.button("Add Project"):
        st.session_state["profile_projects"].append({
            "name": "",
            "description": "",
            "keywords": "",
        })

    for i, project in enumerate(st.session_state["profile_projects"]):
        with st.expander(f"Project #{i + 1}", expanded=True):
            st.session_state.setdefault(f"project_name_{i}", project.get("name", ""))
            st.session_state.setdefault(f"project_description_{i}", project.get("description", ""))
            st.session_state.setdefault(f"project_keywords_{i}", project.get("keywords", ""))

            project["name"] = st.text_input("Project name", key=f"project_name_{i}")

            project["description"] = st.text_area(
                "Project description",
                key=f"project_description_{i}",
            )

            project["keywords"] = st.text_input("Project keywords", key=f"project_keywords_{i}")

    if st.button("Save Profile"):
        education_records = []

        for edu in st.session_state["profile_education"]:
            degree = edu.get("degree", "").strip()
            school = edu.get("school", "").strip()
            focus = parse_comma_list(edu.get("focus", ""))

            if degree or school:
                education_item = {
                    "degree": degree,
                    "school": school,
                }

                if focus:
                    education_item["focus"] = focus

                education_records.append(education_item)

        projects = []

        for project in st.session_state["profile_projects"]:
            if project.get("name", "").strip():
                projects.append({
                    "name": project.get("name", "").strip(),
                    "description": project.get("description", "").strip(),
                    "keywords": parse_comma_list(project.get("keywords", "")),
                })

        profile = {
            CONTACT_KEY: {
                "name": contact_name.strip(),
                "email": contact_email.strip(),
                "phone": contact_phone.strip(),
            },
            "education": education_records,
            "skills": {
                "programming": parse_comma_list(programming),
                "machine_learning": parse_comma_list(ml_skills),
                "tools": parse_comma_list(tools),
                "domains": parse_comma_list(domains),
                "other": parse_comma_list(others),
            },
            "projects": projects,
        }

        save_profile(current_owner(), profile_name, profile)
        st.success(f"Profile '{profile_name}' saved to your account.")
        st.markdown(profile_summary_markdown(profile))


def page_ai_assistant() -> None:
    render_section_header("AI Career Coach", "Run the ReAct agent over job analysis and application memory.")

    user_input = st.text_area(
        "Agent request",
        height = 150,
        value=(
            "Analyze the sample job using the default candidate profile, "
            "save the application, then summarize whether it is a strong fit."
        ),
    )

    st.subheader("Execution Settings")

    use_mock_llm = st.checkbox(
        "Use mock LLM for ReAct loop",
        value=llm_config_problem() is not None,
        key="agent_use_mock_llm",
    )
    enable_reflection = st.checkbox("Enable the reflection step.", value=True)
    use_langchain_reflection = st.checkbox(
        "Use LangChain for reflection step",
        value=False,
        help="Calls OpenAI directly and ignores BASE_URL. Keep off when using Groq or Gemini.",
        disabled=not enable_reflection,
    )
    max_steps = st.number_input("Max ReAct steps", min_value=3, max_value=20, value=5)

    st.subheader("Runtime Context")

    agent_jd_input_mode = st.radio(
        "Agent JD input mode",
        ["Use local path", "Paste JD text"],
        key="agent_jd_input_mode",
    )

    if agent_jd_input_mode == "Use local path":
        default_jd_path = st.text_input(
            "Default job description for the agent to analyze",
            value="data/sample_jd.txt",
            key="agent_jd_path_input",
        )

    else:
        agent_jd_text = st.text_area(
            "Paste a new job description for the agent to analyze",
            height=250,
            placeholder="Paste the full job description here...",
            key="agent_pasted_jd_text",
        )

        if agent_jd_text.strip():
            agent_upload_dir = owner_upload_dir(current_owner())
            agent_upload_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            agent_jd_path = agent_upload_dir / f"agent_pasted_jd_{timestamp}.txt"
            agent_jd_path.write_text(agent_jd_text, encoding="utf-8")

            default_jd_path = str(agent_jd_path)
        else:
            default_jd_path = "data/sample_jd.txt"
            st.info("Paste a JD or the agent will use the default sample JD.")

    agent_profile_input_mode = st.radio(
        "Agent profile input mode",
        ["Use saved profile", "Use local path"],
        key="agent_profile_input_mode",
    )

    if agent_profile_input_mode == "Use saved profile":
        owner = current_owner()
        saved_names = profile_names(owner)

        if saved_names:
            latest_name = st.session_state.get("latest_profile_name")
            default_index = saved_names.index(latest_name) if latest_name in saved_names else 0

            selected_name = st.selectbox(
                "Select profile for agent",
                saved_names,
                index=default_index,
                key="agent_saved_profile_select",
            )
            default_profile_path = export_profile_for_analysis(owner, selected_name)
        else:
            st.warning("No saved profiles found. Please create one in Resume Studio.")
            default_profile_path = "data/candidate_profile.example.json"
    else:
        default_profile_path = st.text_input(
            "Specify your profile path here if needed.",
            value="data/candidate_profile.example.json",
            key="agent_profile_path_input",
        )

    default_retrieval_mode = st.selectbox(
        "Retrieval mode",
        ["keyword", "embedding", "chroma"],
        key = "agent_retrieval_mode"
    )
    default_reflection_provider = st.selectbox(
        "Reflection Provider",
        ["openai", "gemini"],
        disabled=not enable_reflection or not use_langchain_reflection,
    )

    default_model_name = (
        "gpt-4o-mini"
        if default_reflection_provider == "openai"
        else "gemini-3.5-flash"
    )

    reflection_model_name = st.text_input(
        "Reflection model name",
        value=default_model_name,
        disabled=not enable_reflection,
    )

    run_agent_clicked = st.button("Run Agent")

    if run_agent_clicked and not use_mock_llm and llm_config_problem() is not None:
        st.error(f"{llm_config_problem()} Or turn on 'Use mock LLM for ReAct loop'.")
    elif run_agent_clicked:
        try:
            with st.spinner("Running ReAct reasoning loop..."):
                result = run_react_workflow(
                    user_request=user_input,
                    use_mock_llm=use_mock_llm,
                    use_langchain_reflection=use_langchain_reflection,
                    enable_reflection=enable_reflection,
                    reflection_model_name=reflection_model_name ,
                    provider=default_reflection_provider,
                    max_steps=max_steps,
                    default_jd_path=default_jd_path ,
                    default_profile_path=default_profile_path,
                    default_tracker_path="data/applications.json",
                    tracker_store=owner_tracker_store(),
                    default_retrieval_mode=default_retrieval_mode
                )

            st.session_state["ReAct_result"] = result

            st.success("Agent reasoning completed.")

        except Exception as e:
            show_failure("ReAct Loop failed.", e)

    if "ReAct_result" in st.session_state:
        rea_result = st.session_state["ReAct_result"]
        st.subheader("Final Answer")
        with st.container(border=True):
            st.markdown(clean_final_answer(rea_result.get("final_answer", "")))

        all_observations = rea_result["observations"]
        render_react_steps(all_observations)

        if "reflection" in rea_result:
            render_reflection(rea_result["reflection"])

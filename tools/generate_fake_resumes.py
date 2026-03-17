#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Synthetic resume generator for OSWorld HR-style tasks.
Rewritten to use reportlab and output English-only resumes.
"""

from __future__ import annotations

import argparse
import os
import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import List, Dict
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    KeepTogether,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch


# Data lists (unchanged, already English)
WESTERN_FIRST_NAMES = [
    "Alex", "Emily", "Michael", "Sarah", "David", "Jessica", "Daniel", "Laura",
    "James", "Olivia", "Robert", "Sophia", "William", "Emma", "Christopher",
    "Ava", "Matthew", "Isabella", "Andrew", "Mia",
]

WESTERN_LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
    "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
]

JOB_TITLES = [
    "Python Developer",
    "Backend Engineer",
    "Data Analyst",
    "Machine Learning Engineer",
    "Full-Stack Engineer",
    "Test Automation Engineer",
    "DevOps Engineer",
    "Data Engineer",
    "Algorithm Engineer",
    "Software Engineer",
]

SKILLS_CORE = [
    "Python", "Java", "C++", "Go", "Linux", "Docker", "Kubernetes",
    "MySQL", "PostgreSQL", "Redis", "Git", "CI/CD", "RESTful API",
    "Microservices", "Pandas", "NumPy",
    "TensorFlow", "PyTorch", "Scikit-learn", "Deep Learning",
    "NLP", "Transformers", "LangChain", "Hugging Face",
    "Prompt Engineering", "LLM Evaluation",
]

FAKE_COMPANIES = [
    "ExampleTech Labs Inc.",
    "Fictional Data Research Center",
    "Sample Cloud Computing Studio",
    "Demo Software Solutions LLC",
    "Prototype AI Innovations",
    "Mockup Digital Systems",
    "Sandbox Automation Group",
    "Synthetic Information Services",
]

PROJECT_RESP_SNIPPETS = [
    "Designed and implemented the authentication and authorization module",
    "Refactored the order processing workflow and business rules",
    "Implemented log collection and monitoring/alerting rules",
    "Developed data cleaning and reporting scripts",
    "Collaborated with frontend engineers to design and optimize API contracts",
    "Built a recommendation system using deep learning models on millions of user events",
    "Fine-tuned large language models (LLMs) for internal Q&A and document search",
    "Implemented vector search and semantic retrieval over enterprise documents",
    "Designed prompt templates and evaluation pipeline for LLM-based assistants",
    "Deployed NLP services (classification, summarization) with GPU acceleration",
]

PROJECT_TITLES = [
    "Intelligent Recommendation System",
    "Customer Churn Prediction Platform",
    "Internal LLM Assistant for Engineers",
    "Log Analytics and Alerting System",
    "Data Warehouse ETL Automation",
    "Knowledge Base Semantic Search",
    "AI-powered Report Generator",
]

# Synthetic schools (non-real)
SCHOOLS = [
    "Fictional Tech University",
    "Sample Institute of Technology",
    "Mockup Polytechnic College",
    "Demo State University",
    "Prototype Engineering University",
    "Example Science Institute",
    "Sandbox University",
    "Imaginary College of Computing",
    "Simulated Data Academy",
    "Synthetic AI University",
]


@dataclass
class ResumeConfig:
    output_dir: str
    num_resumes: int = 100
    seed: int | None = None
    python_ratio: float = 0.6
    min_years: int = 1
    max_years: int = 10


def generate_resume_pdf(idx: int, cfg: ResumeConfig, output_path: str):
    # --- Generate synthetic candidate data ---
    first = random.choice(WESTERN_FIRST_NAMES)
    last_name = random.choice(WESTERN_LAST_NAMES)
    name = f"{first} {last_name}"
    job_title = random.choice(JOB_TITLES)
    school = random.choice(SCHOOLS)

    years = random.randint(cfg.min_years, cfg.max_years)
    must_have_python = random.random() < cfg.python_ratio
    if must_have_python:
        years = max(years, 5)

    apply_date = f"2024-{random.randint(1,12):02d}-{random.randint(1,28):02d}"
    # 3-3-4 synthetic phone format, varies with idx
    mid_part = 100 + (idx % 900)
    last_part = 1000 + ((idx * 7) % 9000)
    phone = f"555-{mid_part:03d}-{last_part:04d}"
    email = f"{first.lower()}.{last_name.lower()}@example.com"

    skills = random.sample(SKILLS_CORE, k=random.randint(4, 7))
    if must_have_python and "Python" not in skills:
        skills[0] = "Python"

    num_projects = random.randint(1, 3)
    projects = []
    for _ in range(num_projects):
        title = random.choice(PROJECT_TITLES)
        start_year = random.randint(2018, 2023)
        end_year = min(start_year + random.randint(0, 2), 2024)
        period = f"{start_year}–{end_year}"
        lines = random.sample(PROJECT_RESP_SNIPPETS, k=min(2, len(PROJECT_RESP_SNIPPETS)))
        projects.append({"title": title, "period": period, "lines": lines})

    # --- Build PDF with reportlab ---
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        topMargin=0.7 * inch,
        bottomMargin=0.6 * inch,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
    )

    styles = getSampleStyleSheet()
    normal_style = ParagraphStyle(
        'Normal',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        spaceAfter=6,
    )
    name_style = ParagraphStyle(
        'Name',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor("#1a237e"),
        alignment=1,  # center
        spaceAfter=8,
    )
    contact_style = ParagraphStyle(
        'Contact',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor("#666666"),
        alignment=1,
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        'Section',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor("#1a237e"),
        spaceAfter=8,
        leftIndent=0,
        borderLeftWidth=4,
        borderLeftColor=colors.HexColor("#1a237e"),
        paddingLeft=10,
    )

    story = []

    # Header
    story.append(Paragraph(name, name_style))
    contact_text = (
        f"Position: {job_title} | Date: {apply_date} | Experience: {years} years<br/>"
        f"Phone: {phone} | Email: {email} | School: {school}"
    )
    story.append(Paragraph(contact_text, contact_style))
    story.append(Spacer(1, 12))

    # Skills
    story.append(Paragraph("Technical Skills", section_style))
    skill_tags = [f"<b>{s}</b>" for s in skills]
    story.append(Paragraph(", ".join(skill_tags), normal_style))
    story.append(Spacer(1, 12))

    # Education
    story.append(Paragraph("Education", section_style))
    grad_year = 2016 + (idx % 6)
    edu_text = f"<b>{school}</b> — B.S. in Computer Science<br/>Graduation: {grad_year}"
    story.append(Paragraph(edu_text, normal_style))
    story.append(Spacer(1, 12))

    # Work Experience (static example)
    story.append(Paragraph("Work Experience", section_style))
    exp_text = (
        "<b>2020–Present</b> — <b>ABC Tech Inc.</b> — Senior Software Engineer<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;Led backend architecture design and mentored junior engineers.<br/><br/>"
        "<b>2018–2020</b> — <b>XYZ Software LLC</b> — Software Engineer<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;Developed core product features and optimized system performance."
    )
    story.append(Paragraph(exp_text, normal_style))
    story.append(Spacer(1, 12))

    # Projects
    story.append(Paragraph("Project Experience", section_style))
    for proj in projects:
        story.append(Paragraph(f"<b>{proj['title']}</b> ({proj['period']})", normal_style))
        for line in proj["lines"]:
            story.append(Paragraph(f"• {line}", normal_style))
        story.append(Spacer(1, 6))

    # Final build
    doc.build(story)


def generate_resumes(cfg: ResumeConfig) -> None:
    os.makedirs(cfg.output_dir, exist_ok=True)
    if cfg.seed is not None:
        random.seed(cfg.seed)

    for i in range(1, cfg.num_resumes + 1):
        filename = f"resume_{i:04d}.pdf"
        path = os.path.join(cfg.output_dir, filename)
        generate_resume_pdf(i, cfg, path)


def parse_args() -> ResumeConfig:
    parser = argparse.ArgumentParser(description="Generate synthetic English resumes using reportlab.")
    parser.add_argument(
        "--output-dir",
        type=str,
        default="/home/user/Resumes",
        help="Directory to store generated resume PDFs",
    )
    parser.add_argument(
        "--num-resumes",
        type=int,
        default=100,
        help="Number of resumes to generate",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility",
    )
    parser.add_argument(
        "--python-ratio",
        type=float,
        default=0.6,
        help="Fraction of resumes that mention Python and 5+ years experience",
    )
    args = parser.parse_args()
    return ResumeConfig(
        output_dir=args.output_dir,
        num_resumes=args.num_resumes,
        seed=args.seed,
        python_ratio=args.python_ratio,
    )


def main() -> None:
    cfg = parse_args()
    generate_resumes(cfg)
    print(f"Generated {cfg.num_resumes} English resumes into: {cfg.output_dir}")


if __name__ == "__main__":
    main()
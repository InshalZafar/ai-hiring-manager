"""CLI entry point. Shows JD, runs the graph, prints a dashboard-style result."""
import os
import sys
import time

# Make the multi_agent package importable when run directly (python main.py)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markup import escape
from multi_agent import utils as U
from multi_agent.graph import build_graph
from multi_agent.dashboard import save_txt_report, generate_html_dashboard

console = Console()
app = build_graph()


def show_jd():
    console.print(Panel(U.JOB_DESCRIPTION, title="Job Description", border_style="cyan"))


def get_resume_text() -> str:
    """Ask user to paste resume text directly. Type END on its own line to finish."""
    console.print("\n[cyan]Paste the resume text below. Type END on a new line when done:[/cyan]\n")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip().upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines)


def show_graph():
    console.print(Panel(app.get_graph().draw_mermaid(), title="Graph Structure (Mermaid)", border_style="magenta"))


def run_analysis(resume_text: str):
    if not resume_text.strip():
        console.print("[red]No resume text provided — nothing to analyze.[/red]")
        return

    state = {"resume_text": resume_text}
    node_name = "start"
    try:
        console.print("[bold green]Running ATS pipeline...[/bold green]")
        for step in app.stream(state, stream_mode="updates"):
            for node_name, node_output in step.items():
                ts = time.strftime("%H:%M:%S")
                console.rule(f"[cyan]{node_name}[/cyan] [dim]({ts})[/dim]")
                for k, v in node_output.items():
                    console.print(f"  [dim]{k}:[/dim] {v}")
                    state[k] = v
    except Exception as e:
        console.print(f"\n[bold red]Pipeline failed at node '{node_name}':[/bold red] {type(e).__name__}: {e}")
        console.print("[yellow]Check that Ollama is running and the required models are pulled "
                       "(qwen2.5:7b, qwen3:8b). Nothing was saved for this run.[/yellow]")
        return

    print_result(state)

    try:
        txt_path = save_txt_report(state)
        html_path = generate_html_dashboard(state)
        console.print(f"\n[green]Saved report:[/green] {txt_path}")
        console.print(f"[green]Saved dashboard:[/green] {html_path}")
    except Exception as e:
        console.print(f"\n[bold red]Analysis succeeded but saving files failed:[/bold red] {type(e).__name__}: {e}")
        console.print("[yellow]Results above are still valid — only the file save failed.[/yellow]")


def print_result(r: dict):
    scores = r["scores"]
    if not r["review"].passed:
        console.print(Panel(escape(r["review"].reason), title="Reviewer flagged this score: double-check it", border_style="yellow"))
    console.print(Panel(f"[bold]{r['profile'].name}[/bold]\nOverall: {scores['overall']}/10  |  "
                         f"ATS: {scores['percent']}%  |  {scores['recommendation']}", title="Result", border_style="green"))

    t = Table(title="Score Breakdown")
    t.add_column("Category"); t.add_column("Score", justify="right")
    for k in ["skills", "experience", "projects", "responsibilities", "education"]:
        t.add_row(k.capitalize(), str(scores[k]))
    console.print(t)

    gaps = r["gaps"]
    console.print(f"[green]Strong:[/green] {', '.join(gaps['strong']) or '-'}")
    console.print(f"[yellow]Partial:[/yellow] {', '.join(gaps['weak']) or '-'}")
    console.print(f"[red]Missing:[/red] {', '.join(gaps['missing']) or '-'}")

    # ---- Candidate dashboard ----
    console.rule("[bold]Candidate Dashboard")
    prep = r["candidate_prep"]
    console.print(f"[bold]Focus more on (high priority):[/bold] {', '.join(prep.high_priority) or '-'}")
    console.print(f"[bold]Medium priority:[/bold] {', '.join(prep.medium_priority) or '-'}")
    console.print(f"[bold]Topics to revise:[/bold] {', '.join(prep.topics_to_revise) or '-'}")
    console.print(f"\n[bold]Practice questions ({len(r['candidate_questions'].questions)} total):[/bold]")
    for cat in ["technical", "project", "gap", "behavioral"]:
        qs = [q for q in r["candidate_questions"].questions if q.category == cat]
        if qs:
            console.print(f"\n  [bold underline]{cat.upper()}[/bold underline]")
            for q in qs:
                console.print(f"  [{q.difficulty}] {q.question}")

    # ---- Interviewer dashboard ----
    console.rule("[bold]Interviewer Dashboard")
    console.print(f"[bold]{len(r['interviewer_questions'].questions)} verification questions total[/bold]")
    for cat in ["technical", "project", "gap", "behavioral"]:
        qs = [q for q in r["interviewer_questions"].questions if q.category == cat]
        if qs:
            console.print(f"\n[bold underline]{cat.upper()}[/bold underline]")
            for q in qs:
                console.print(f"\n[bold]{q.question}[/bold]  ([{q.difficulty}])")
                console.print(f"  Expect: {', '.join(q.expected_concepts)}")
                console.print(f"  [red]Red flags:[/red] {', '.join(q.red_flags)}")


def main():
    show_jd()
    while True:
        console.print("\n1. Paste Resume Text\n2. Analyze from File (.pdf/.docx/.txt)\n3. View Job Description\n4. View Graph Structure\n5. Exit")
        choice = console.input("\nChoose: ").strip()
        if choice == "1":
            resume_text = get_resume_text()
            run_analysis(resume_text)
        elif choice == "2":
            path = console.input("Resume path: ").strip()
            try:
                resume_text = U.parse_resume(path)
            except Exception as e:
                console.print(f"[red]Could not read resume:[/red] {type(e).__name__}: {e}")
                continue
            run_analysis(resume_text)
        elif choice == "3":
            show_jd()
        elif choice == "4":
            show_graph()
        elif choice == "5":
            break
        else:
            console.print("[red]Invalid choice[/red]")


if __name__ == "__main__":
    main()


















# """CLI entry point. Shows JD, runs the graph, prints a dashboard-style result."""
# import time
# from rich.console import Console
# from rich.table import Table
# from rich.panel import Panel
# import utils as U
# from graph import build_graph
# from dashboard import save_txt_report, generate_html_dashboard

# console = Console()
# app = build_graph()


# def show_jd():
#     console.print(Panel(U.JOB_DESCRIPTION, title="Job Description", border_style="cyan"))


# def get_resume_text() -> str:
#     """Ask user to paste resume text directly. Type END on its own line to finish."""
#     console.print("\n[cyan]Paste the resume text below. Type END on a new line when done:[/cyan]\n")
#     lines = []
#     while True:
#         line = input()
#         if line.strip() == "END":
#             break
#         lines.append(line)
#     return "\n".join(lines)


# def show_graph():
#     console.print(Panel(app.get_graph().draw_mermaid(), title="Graph Structure (Mermaid)", border_style="magenta"))


# def run_analysis(resume_text: str):
#     state = {"resume_text": resume_text}
#     with console.status("[bold green]Running ATS pipeline...") as status:
#         for step in app.stream(state, stream_mode="debug"):
#             node_name = step.get("payload", {}).get("name", "?")
#             node_output = step.get("payload", {}).get("result", [])
#             ts = time.strftime("%H:%M:%S")
#             console.rule(f"[cyan]{node_name}[/cyan] [dim]({ts})[/dim]")
#             for k, v in node_output:
#                 console.print(f"  [dim]{k}:[/dim] {v}")
#                 state[k] = v
#     print_result(state)
#     txt_path = save_txt_report(state)
#     html_path = generate_html_dashboard(state)
#     console.print(f"\n[green]Saved report:[/green] {txt_path}")
#     console.print(f"[green]Saved dashboard:[/green] {html_path}")


# def print_result(r: dict):
#     scores = r["scores"]
#     console.print(Panel(f"[bold]{r['profile'].name}[/bold]\nOverall: {scores['overall']}/10  |  "
#                          f"ATS: {scores['percent']}%  |  {scores['recommendation']}", title="Result", border_style="green"))

#     t = Table(title="Score Breakdown")
#     t.add_column("Category"); t.add_column("Score", justify="right")
#     for k in ["skills", "experience", "projects", "responsibilities", "education"]:
#         t.add_row(k.capitalize(), str(scores[k]))
#     console.print(t)

#     gaps = r["gaps"]
#     console.print(f"[green]Strong:[/green] {', '.join(gaps['strong']) or '-'}")
#     console.print(f"[yellow]Partial:[/yellow] {', '.join(gaps['weak']) or '-'}")
#     console.print(f"[red]Missing:[/red] {', '.join(gaps['missing']) or '-'}")

#     # ---- Candidate dashboard ----
#     console.rule("[bold]Candidate Dashboard")
#     prep = r["candidate_prep"]
#     console.print(f"[bold]Focus more on (high priority):[/bold] {', '.join(prep.high_priority) or '-'}")
#     console.print(f"[bold]Medium priority:[/bold] {', '.join(prep.medium_priority) or '-'}")
#     console.print(f"[bold]Topics to revise:[/bold] {', '.join(prep.topics_to_revise) or '-'}")
#     console.print("\n[bold]Practice questions for candidate:[/bold]")
#     for q in r["candidate_questions"].questions:
#         console.print(f"  [{q.difficulty}] {q.question}")

#     # ---- Interviewer dashboard ----
#     console.rule("[bold]Interviewer Dashboard")
#     for q in r["interviewer_questions"].questions:
#         console.print(f"\n[bold]{q.question}[/bold]  ([{q.difficulty}])")
#         console.print(f"  Expect: {', '.join(q.expected_concepts)}")
#         console.print(f"  [red]Red flags:[/red] {', '.join(q.red_flags)}")


# def main():
#     show_jd()
#     while True:
#         console.print("\n1. Paste Resume Text\n2. Analyze from File (.pdf/.docx/.txt)\n3. View Job Description\n4. View Graph Structure\n5. Exit")
#         choice = console.input("\nChoose: ").strip()
#         if choice == "1":
#             resume_text = get_resume_text()
#             run_analysis(resume_text)
#         elif choice == "2":
#             path = console.input("Resume path: ").strip()
#             run_analysis(U.parse_resume(path))
#         elif choice == "3":
#             show_jd()
#         elif choice == "4":
#             show_graph()
#         elif choice == "5":
#             break
#         else:
#             console.print("[red]Invalid choice[/red]")


# if __name__ == "__main__":
#     main()
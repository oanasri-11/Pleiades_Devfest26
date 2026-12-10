#  Hackathon Git & GitHub Survival Guide

Welcome to the hackathon! To move fast without breaking things (or spending 3 hours resolving merge conflicts at 4:00 AM), everyone on the team must follow these rules.

---

##  The Golden Rules

1. **NEVER push directly to `main` (or `master`).** 
   * `main` is strictly for working, demo-ready code. 
2. **One Feature = One Branch.** 
   * Do not build multiple unrelated features on the same branch.
3. **Pull before you push. Pull before you code.**
   * Always sync with the latest `main` before starting new work and right before opening a Pull Request (PR).
4. **Communicate before touching shared files.**
   * If you need to edit a core file (like `App.jsx`, `index.html`, `package.json`, or global CSS), announce it in the team chat first.

---

##  Branch Naming Convention

Keep branch names short, clear, and prefixed with the type of work you are doing:

* `feat/feature-name` — For new features (e.g., `feat/user-auth`, `feat/ai-chatbot`)
* `fix/bug-name` — For bug fixes (e.g., `fix/login-crash`)
* `ui/component-name` — For styling and frontend layouts (e.g., `ui/navbar`)
* `docs/topic` — For README or pitch deck notes (e.g., `docs/readme`)

---

## 🔄 The Standard Workflow (Step-by-Step)

### 1. Starting a New Task
Always branch off the most up-to-date `main` branch:
```bash
git checkout main
git pull origin main
git checkout -b feat/your-feature-name
```

### 2. Saving Your Work (Committing)
Commit often with clear, short messages so you have safe checkpoints:
```bash
git add .
git commit -m "feat: add login form validation"
```

### 3. Syncing & Pushing Your Code
Before pushing, pull any recent changes from `main` into your branch to resolve conflicts locally while they are still small:
```bash
git fetch origin
git merge origin/main
# (If there are conflicts, resolve them in your editor now, then commit)

git push origin feat/your-feature-name
```

### 4. Merging via Pull Request (PR)
1. Go to GitHub and open a **Pull Request** from your branch into `main`.
2. Tag at least **one teammate** in the chat to review/approve it.
3. Once merged, delete your old branch on GitHub and start fresh for your next task.

---

## 🛡️ How to Avoid Overlapping Work

* **Divide by Files/Folders:** Structure your project so people work in separate files (e.g., `components/Header.js`, `components/Dashboard.js`, `api/routes.js`) rather than everyone editing one massive file.
* **Claim Your Task:** Before coding, post in the team chat: *"I am working on [Feature X] in `[file/folder]`."*
* **Keep PRs Small:** Don't hoard code for 8 hours. Merge small, working pieces every 1–2 hours. Smaller PRs = fewer conflicts.
* **Never Commit Secrets or Junk:** Ensure `.env`, `node_modules/`, `__pycache__/`, and `.DS_Store` are in your `.gitignore` before the first push.

---

##  "Help! I have a merge conflict!"

Don't panic and **do not use `--force` (`git push -f`)**!
1. Ask the teammate who last edited that file to hop on a quick 2-minute screen share with you.
2. Open the conflicted file in VS Code and choose whether to keep **Current Change**, **Incoming Change**, or **Both**.
3. Test that the app still runs without errors.
4. Run `git add .` and `git commit -m "fix: resolve merge conflict"` and push!


## عبد الرحمان حفظه الله  وقدس الله سره

<img width="1051" height="620" alt="image" src="https://github.com/user-attachments/assets/50ad7ba3-3143-4a01-a8ff-d3e37c3bf9dd" />

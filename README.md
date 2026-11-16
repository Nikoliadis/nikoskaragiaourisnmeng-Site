# 📚 Educational Website for a Mechanical Engineering Teacher

**🌐 Live: [nikoskaragiaourisnmeng.gr](https://nikoskaragiaourisnmeng.gr)**

*English · [Ελληνικά (setup & admin guide)](README.el.md)*

A production website I built for a vocational school teacher (Mechanical Engineer,
ΠΕ82). Students browse and download study material: Panhellenic exam papers,
vocational high school (ΕΠΑΛ) books, exercises, vocational training resources
and university admissions info. The teacher runs everything from a Greek admin
panel, **with no code involved**.

![Django](https://img.shields.io/badge/Django%206-092E20?style=for-the-badge&logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS%20v4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
![HTMX](https://img.shields.io/badge/HTMX-3366CC?style=for-the-badge&logo=htmx&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-009639?style=for-the-badge&logo=nginx&logoColor=white)
![Gunicorn](https://img.shields.io/badge/Gunicorn-499848?style=for-the-badge&logo=gunicorn&logoColor=white)

---

## ✨ Features

- **Content sections** for Panhellenic exams, ΕΠΑΛ books, vocational high schools, vocational training and higher education. Each has its own categories, documents and external links.
- **Admin panel** (django-unfold, fully in Greek) where the teacher uploads files, writes announcements and organises the menu.
- **Protected downloads.** Uploaded files are stored outside the web root and served through a Django view.
- **Announcements** with a rich-text editor. HTML is sanitised on save.
- **Contact form** powered by HTMX (no page reload), with rate limiting and email notifications to the teacher.
- **Light / dark theme**, responsive layout and self-hosted fonts and JS (no Google Fonts or CDNs).
- **SEO-ready** with a sitemap and clean Greek (unicode) slugs.
- **Bulk import** of links from an Excel workbook via a custom management command (`import_links`).

## 🔒 Security

The project was audited against **OWASP Top 10 (2021)** and **OWASP ASVS Level 2**,
and its security score went from **62 to 88 / 100** (the full report is in [SECURITY.md](SECURITY.md)). Highlights:

| Area | Measure |
|---|---|
| Passwords | **Argon2id** hashing (OWASP recommended) |
| Brute force | **django-axes** login lockout, **django-ratelimit** on the contact form |
| XSS | **nh3** sanitising of admin-written HTML before it reaches the database, strict **Content-Security-Policy** (django-csp) |
| File uploads | Magic-byte MIME sniffing (`filetype`), extension allow-list, path-traversal hardening, storage outside the web root |
| Deployment | `manage.py check --deploy` clean, `pip-audit` with no known vulnerabilities, app runs as a non-root user |

## 🧪 Tests

**109 automated tests** cover models, views, upload hardening, sanitising, static assets,
rate limiting and the admin workflows.

```bash
cd Backend
python manage.py test content
```

## 🚀 Deployment

The site runs in production on **Ubuntu + Nginx + Gunicorn** under **systemd**, with log
rotation. Ready-made configs and a step-by-step guide are in [`deploy/`](deploy/).

## 🗂️ Project structure

```
Backend/     Django project: config/ (settings, urls) and content/ (models, views, admin, validators, tests)
Frontend/    Templates, Tailwind sources and static files (htmx, fonts, images)
Database/    SQLite DB and uploaded media (never committed)
deploy/      nginx.conf, gunicorn.conf.py, systemd unit, logrotate, deploy guide
```

## 🛠️ Run locally

```bash
python -m venv venv
venv\Scripts\activate             # Windows (Linux/macOS: source venv/bin/activate)
pip install -r Backend/requirements.txt
copy .env.example .env            # then set DJANGO_SECRET_KEY
cd Backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The full guide (Tailwind build, menu setup, email notifications, common issues) is in
[README.el.md](README.el.md), written in Greek for the site owner.

---

Built and maintained by **[Nikolaos Nikoliadis](https://github.com/Nikoliadis)**.

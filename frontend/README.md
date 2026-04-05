# AI Gym & Fitness Assistant — Frontend

## Tech Stack
- **Next.js 14** (App Router)
- **TypeScript**
- **Tailwind CSS**
- **Zustand** (state management)
- **Axios** (API calls)
- **Recharts** (charts)
- **react-webcam** (webcam capture for pose detection)
- **lucide-react** (icons)

## Pages

| Route | File | Module |
|---|---|---|
| `/` | `app/page.tsx` | Dashboard |
| `/login` | `app/login/page.tsx` | Auth |
| `/workout` | `app/workout/page.tsx` | Module 1 – AI Gym Trainer |
| `/diet` | `app/diet/page.tsx` | Module 2 – Dietician |
| `/iot` | `app/iot/page.tsx` | Module 3 – Smart Gym |
| `/habits` | `app/habits/page.tsx` | Module 4 – Habit Tracker |
| `/chat` | `app/chat/page.tsx` | Module 5 – Gym Buddy AI |
| `/pose` | `app/pose/page.tsx` | Module 6 – Performance |
| `/gyms` | `app/gyms/page.tsx` | Module 7 – Gym Finder |
| `/programs` | `app/programs/page.tsx` | Module 7 – Programs |

## Setup

```bash
# 1. Install dependencies
npm install

# 2. Configure environment
cp .env.local.example .env.local
# Edit NEXT_PUBLIC_API_URL if your backend is not on localhost:8000

# 3. Run development server
npm run dev
# → http://localhost:3000
```

## Environment Variables

```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Notes
- Make sure the **backend is running** on port 8000 before starting the frontend
- The `/workout` page requires **camera access** in your browser
- The `/chat` page requires **Ollama running** locally (`ollama serve`)

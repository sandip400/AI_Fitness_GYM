import type { Metadata } from 'next'
import './globals.css'
import NavBar from '@/components/NavBar'

export const metadata: Metadata = {
  title: 'AI Gym Assistant',
  description: 'Your all-in-one AI fitness companion',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-gray-50 min-h-screen">
        <div className="flex min-h-screen">
          <NavBar />
          {/* Main content — offset for sidebar */}
          <main className="flex-1 ml-0 md:ml-56 p-4 md:p-8">
            {children}
          </main>
        </div>
      </body>
    </html>
  )
}

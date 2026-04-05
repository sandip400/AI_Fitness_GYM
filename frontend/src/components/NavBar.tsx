'use client'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import useStore from '@/store/useStore'
import {
  LayoutDashboard, Dumbbell, Apple, MessageCircle,
  Brain, Activity, MapPin, LogOut, Wifi
} from 'lucide-react'
import clsx from 'clsx'

const NAV = [
  { href: '/',         label: 'Dashboard',    icon: LayoutDashboard },
  { href: '/workout',  label: 'Workout',       icon: Dumbbell },
  { href: '/diet',     label: 'Diet & Meals',  icon: Apple },
  { href: '/habits',   label: 'Habit Tracker', icon: Brain },
  { href: '/chat',     label: 'Gym Buddy AI',  icon: MessageCircle },
  { href: '/pose',     label: 'Performance',   icon: Activity },
  { href: '/gyms',     label: 'Find Gyms',     icon: MapPin },
  { href: '/programs', label: 'Programs',      icon: Dumbbell },
  { href: '/iot',      label: 'Smart Gym',     icon: Wifi },
]

export default function NavBar() {
  const pathname = usePathname()
  const router   = useRouter()
  const { user, isAuthenticated, logout } = useStore()

  if (!isAuthenticated) return null

  function handleLogout() {
    logout()
    router.push('/login')
  }

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden md:flex fixed top-0 left-0 h-full w-56 bg-white border-r border-gray-200 flex-col z-30">
        {/* Logo */}
        <div className="flex items-center gap-2 px-5 py-5 border-b border-gray-100">
          <div className="bg-blue-600 text-white p-1.5 rounded-lg">
            <Dumbbell size={18} />
          </div>
          <span className="font-bold text-gray-900 text-sm">AI Gym</span>
        </div>

        {/* User badge */}
        {user && (
          <div className="px-4 py-3 border-b border-gray-100">
            <p className="text-xs font-medium text-gray-800 truncate">{user.full_name}</p>
            <p className="text-xs text-gray-400 capitalize">{user.fitness_goal?.replace('_', ' ')}</p>
          </div>
        )}

        {/* Nav links */}
        <nav className="flex-1 py-3 overflow-y-auto">
          {NAV.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href}
              className={clsx(
                'flex items-center gap-3 px-4 py-2.5 text-sm transition-colors mx-2 rounded-lg',
                pathname === href
                  ? 'bg-blue-50 text-blue-700 font-medium'
                  : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              )}>
              <Icon size={16} />
              {label}
            </Link>
          ))}
        </nav>

        {/* Logout */}
        <div className="px-4 py-4 border-t border-gray-100">
          <button onClick={handleLogout}
            className="flex items-center gap-2 text-sm text-gray-500 hover:text-red-500 transition-colors w-full">
            <LogOut size={16} />
            Sign out
          </button>
        </div>
      </aside>

      {/* Mobile bottom nav */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-white border-t border-gray-200 z-30 flex justify-around px-2 py-2">
        {NAV.slice(0, 5).map(({ href, label, icon: Icon }) => (
          <Link key={href} href={href}
            className={clsx(
              'flex flex-col items-center gap-0.5 px-2 py-1 rounded-lg text-xs',
              pathname === href ? 'text-blue-600' : 'text-gray-500'
            )}>
            <Icon size={20} />
            <span>{label.split(' ')[0]}</span>
          </Link>
        ))}
      </nav>
    </>
  )
}

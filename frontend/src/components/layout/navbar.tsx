'use client'

import { useState } from 'react'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { Play, Menu, X, Upload, Search, User, LogIn } from 'lucide-react'

const navLinks = [
  { href: '/', label: 'Home' },
  { href: '/search', label: 'Search' },
  { href: '/library', label: 'Library' },
  { href: '/upload', label: 'Upload' },
]

export function Navbar() {
  const [isOpen, setIsOpen] = useState(false)
  const [isAuthenticated] = useState(false) // TODO: Connect to auth state

  return (
    <nav className="fixed top-0 left-0 right-0 z-50">
      <div className="glass border-b border-surface-700/30">
        <div className="max-w-7xl mx-auto px-6">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <Link href="/" className="flex items-center gap-2 group">
              <motion.div
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className="w-9 h-9 rounded-xl bg-gradient-to-br from-primary-500 to-accent-500 
                         flex items-center justify-center shadow-lg shadow-primary-500/25
                         group-hover:shadow-primary-500/40 transition-shadow duration-300"
              >
                <Play className="w-4 h-4 text-white fill-white" />
              </motion.div>
              <span className="font-display font-bold text-lg hidden sm:block">
                VideoLens
              </span>
            </Link>

            {/* Desktop Navigation */}
            <div className="hidden md:flex items-center gap-1">
              {navLinks.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  className="px-4 py-2 text-surface-300 hover:text-surface-100 
                           hover:bg-surface-800/50 rounded-lg transition-all duration-200"
                >
                  {link.label}
                </Link>
              ))}
            </div>

            {/* Actions */}
            <div className="flex items-center gap-3">
              <button className="btn-ghost hidden sm:flex">
                <Search className="w-5 h-5" />
              </button>
              
              {isAuthenticated ? (
                <button className="w-9 h-9 rounded-full bg-surface-700 hover:bg-surface-600 
                               flex items-center justify-center transition-colors duration-200">
                  <User className="w-5 h-5 text-surface-300" />
                </button>
              ) : (
                <Link href="/login" className="btn-primary text-sm py-2">
                  <LogIn className="w-4 h-4 mr-2" />
                  Sign In
                </Link>
              )}

              {/* Mobile menu button */}
              <button
                onClick={() => setIsOpen(!isOpen)}
                className="md:hidden btn-ghost p-2"
              >
                {isOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Mobile Navigation */}
      <motion.div
        initial={false}
        animate={isOpen ? { height: 'auto', opacity: 1 } : { height: 0, opacity: 0 }}
        className="md:hidden overflow-hidden glass border-b border-surface-700/30"
      >
        <div className="px-6 py-4 space-y-2">
          {navLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setIsOpen(false)}
              className="block px-4 py-3 text-surface-300 hover:text-surface-100 
                       hover:bg-surface-800/50 rounded-lg transition-all duration-200"
            >
              {link.label}
            </Link>
          ))}
        </div>
      </motion.div>
    </nav>
  )
}


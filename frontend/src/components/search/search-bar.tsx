'use client'

import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Search, Mic, Image, X, Sparkles } from 'lucide-react'

interface SearchBarProps {
  value: string
  onChange: (value: string) => void
  onSearch: () => void
  placeholder?: string
}

const searchModes = [
  { id: 'text', icon: Search, label: 'Text' },
  { id: 'voice', icon: Mic, label: 'Voice' },
  { id: 'image', icon: Image, label: 'Image' },
]

export function SearchBar({
  value,
  onChange,
  onSearch,
  placeholder = 'Search videos by describing what you\'re looking for...',
}: SearchBarProps) {
  const [isFocused, setIsFocused] = useState(false)
  const [activeMode, setActiveMode] = useState('text')
  const inputRef = useRef<HTMLInputElement>(null)

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSearch()
  }

  const handleClear = () => {
    onChange('')
    inputRef.current?.focus()
  }

  return (
    <form onSubmit={handleSubmit} className="relative">
      <motion.div
        animate={{
          boxShadow: isFocused 
            ? '0 0 0 2px rgba(14, 165, 233, 0.3), 0 20px 40px -10px rgba(0, 0, 0, 0.3)'
            : '0 10px 30px -10px rgba(0, 0, 0, 0.2)',
        }}
        className={`
          relative flex items-center gap-3 px-5 py-4
          bg-surface-800/60 backdrop-blur-xl 
          border rounded-2xl
          transition-colors duration-300
          ${isFocused ? 'border-primary-500/50' : 'border-surface-700/50'}
        `}
      >
        {/* Search mode selector */}
        <div className="flex items-center gap-1 border-r border-surface-700/50 pr-3">
          {searchModes.map((mode) => (
            <button
              key={mode.id}
              type="button"
              onClick={() => setActiveMode(mode.id)}
              className={`
                p-2 rounded-lg transition-all duration-200
                ${activeMode === mode.id 
                  ? 'bg-primary-500/20 text-primary-400' 
                  : 'text-surface-400 hover:text-surface-200 hover:bg-surface-700/50'}
              `}
              title={mode.label}
            >
              <mode.icon className="w-5 h-5" />
            </button>
          ))}
        </div>

        {/* Input */}
        <div className="flex-1 relative">
          <input
            ref={inputRef}
            type="text"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onFocus={() => setIsFocused(true)}
            onBlur={() => setIsFocused(false)}
            placeholder={placeholder}
            className="w-full bg-transparent text-surface-100 placeholder-surface-400
                     text-lg focus:outline-none"
          />
        </div>

        {/* Clear button */}
        <AnimatePresence>
          {value && (
            <motion.button
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              type="button"
              onClick={handleClear}
              className="p-2 text-surface-400 hover:text-surface-200 
                       hover:bg-surface-700/50 rounded-lg transition-colors duration-200"
            >
              <X className="w-5 h-5" />
            </motion.button>
          )}
        </AnimatePresence>

        {/* Search button */}
        <motion.button
          type="submit"
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          className="flex items-center gap-2 px-5 py-2.5 
                   bg-gradient-to-r from-primary-600 to-primary-500 
                   hover:from-primary-500 hover:to-primary-400
                   text-white font-medium rounded-xl
                   shadow-lg shadow-primary-500/25 hover:shadow-primary-500/40
                   transition-all duration-300"
        >
          <Sparkles className="w-4 h-4" />
          <span className="hidden sm:inline">Search</span>
        </motion.button>
      </motion.div>

      {/* AI hint */}
      <motion.p
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="absolute -bottom-8 left-0 right-0 text-center text-sm text-surface-500"
      >
        <Sparkles className="w-3 h-3 inline mr-1" />
        Try: "sunset on the beach" or "someone playing piano"
      </motion.p>
    </form>
  )
}


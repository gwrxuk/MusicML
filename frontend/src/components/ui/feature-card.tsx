'use client'

import { motion } from 'framer-motion'
import { LucideIcon } from 'lucide-react'

interface FeatureCardProps {
  icon: LucideIcon
  title: string
  description: string
}

export function FeatureCard({ icon: Icon, title, description }: FeatureCardProps) {
  return (
    <motion.div
      whileHover={{ y: -4 }}
      className="card group h-full"
    >
      <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-primary-500/20 to-accent-500/20
                    flex items-center justify-center mb-5
                    group-hover:from-primary-500/30 group-hover:to-accent-500/30
                    transition-colors duration-300">
        <Icon className="w-6 h-6 text-primary-400 group-hover:text-primary-300 transition-colors" />
      </div>
      <h3 className="text-xl font-display font-semibold text-surface-100 mb-3">
        {title}
      </h3>
      <p className="text-surface-400 leading-relaxed">
        {description}
      </p>
    </motion.div>
  )
}


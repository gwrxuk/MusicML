'use client'

import { motion } from 'framer-motion'
import { VideoCard } from './video-card'
import { VideoCardSkeleton } from './video-card-skeleton'

interface Video {
  id: string
  title: string
  description?: string
  thumbnailUrl?: string
  duration?: number
  createdAt: string
  ownerUsername?: string
  tags: string[]
}

interface VideoGridProps {
  videos: Video[]
  isLoading?: boolean
}

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: {
      staggerChildren: 0.05,
    },
  },
}

const item = {
  hidden: { opacity: 0, y: 20 },
  show: { opacity: 1, y: 0 },
}

export function VideoGrid({ videos, isLoading }: VideoGridProps) {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
        {Array.from({ length: 8 }).map((_, i) => (
          <VideoCardSkeleton key={i} />
        ))}
      </div>
    )
  }

  if (videos.length === 0) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="text-center py-20"
      >
        <div className="w-20 h-20 mx-auto mb-6 rounded-full bg-surface-800/50 
                      flex items-center justify-center">
          <span className="text-4xl">🎬</span>
        </div>
        <h3 className="text-xl font-medium text-surface-200 mb-2">
          No videos yet
        </h3>
        <p className="text-surface-400">
          Upload your first video to get started
        </p>
      </motion.div>
    )
  }

  return (
    <motion.div
      variants={container}
      initial="hidden"
      animate="show"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6"
    >
      {videos.map((video) => (
        <motion.div key={video.id} variants={item}>
          <VideoCard video={video} />
        </motion.div>
      ))}
    </motion.div>
  )
}


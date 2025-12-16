'use client'

import { useState } from 'react'
import Image from 'next/image'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { Play, Clock, MoreVertical, Tag } from 'lucide-react'
import { formatDuration, formatRelativeTime } from '@/lib/utils'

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

interface VideoCardProps {
  video: Video
}

export function VideoCard({ video }: VideoCardProps) {
  const [isHovered, setIsHovered] = useState(false)

  return (
    <Link href={`/video/${video.id}`}>
      <motion.article
        onHoverStart={() => setIsHovered(true)}
        onHoverEnd={() => setIsHovered(false)}
        whileHover={{ y: -4 }}
        className="video-card h-full flex flex-col"
      >
        {/* Thumbnail */}
        <div className="relative aspect-video overflow-hidden rounded-t-xl bg-surface-800">
          {video.thumbnailUrl ? (
            <Image
              src={video.thumbnailUrl}
              alt={video.title}
              fill
              className="object-cover transition-transform duration-500 group-hover:scale-105"
            />
          ) : (
            <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-surface-800 to-surface-900">
              <Play className="w-12 h-12 text-surface-600" />
            </div>
          )}

          {/* Overlay on hover */}
          <motion.div
            initial={false}
            animate={{ opacity: isHovered ? 1 : 0 }}
            className="absolute inset-0 bg-gradient-to-t from-surface-950/90 via-surface-950/20 to-transparent"
          />

          {/* Play button */}
          <motion.div
            initial={false}
            animate={{ 
              opacity: isHovered ? 1 : 0,
              scale: isHovered ? 1 : 0.8,
            }}
            className="absolute inset-0 flex items-center justify-center"
          >
            <div className="w-14 h-14 rounded-full bg-primary-500/90 backdrop-blur-sm
                          flex items-center justify-center shadow-lg shadow-primary-500/30">
              <Play className="w-6 h-6 text-white fill-white ml-1" />
            </div>
          </motion.div>

          {/* Duration badge */}
          {video.duration && (
            <div className="absolute bottom-2 right-2 px-2 py-1 rounded-md
                          bg-surface-950/80 backdrop-blur-sm text-xs font-medium">
              {formatDuration(video.duration)}
            </div>
          )}
        </div>

        {/* Content */}
        <div className="flex-1 p-4 flex flex-col">
          <div className="flex items-start justify-between gap-2 mb-2">
            <h3 className="font-medium text-surface-100 line-clamp-2 group-hover:text-primary-400 transition-colors">
              {video.title}
            </h3>
            <button 
              onClick={(e) => e.preventDefault()}
              className="p-1 text-surface-500 hover:text-surface-300 
                       hover:bg-surface-700/50 rounded transition-colors flex-shrink-0"
            >
              <MoreVertical className="w-4 h-4" />
            </button>
          </div>

          {video.description && (
            <p className="text-sm text-surface-400 line-clamp-2 mb-3">
              {video.description}
            </p>
          )}

          {/* Tags */}
          {video.tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mb-3">
              {video.tags.slice(0, 3).map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center gap-1 px-2 py-0.5 
                           bg-surface-700/50 rounded-full text-xs text-surface-400"
                >
                  <Tag className="w-3 h-3" />
                  {tag}
                </span>
              ))}
              {video.tags.length > 3 && (
                <span className="px-2 py-0.5 text-xs text-surface-500">
                  +{video.tags.length - 3} more
                </span>
              )}
            </div>
          )}

          {/* Meta */}
          <div className="mt-auto flex items-center gap-3 text-xs text-surface-500">
            {video.ownerUsername && (
              <span>{video.ownerUsername}</span>
            )}
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {formatRelativeTime(video.createdAt)}
            </span>
          </div>
        </div>
      </motion.article>
    </Link>
  )
}


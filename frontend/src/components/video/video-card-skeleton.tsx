'use client'

export function VideoCardSkeleton() {
  return (
    <div className="video-card h-full flex flex-col animate-pulse">
      {/* Thumbnail skeleton */}
      <div className="aspect-video rounded-t-xl bg-surface-800 shimmer" />

      {/* Content skeleton */}
      <div className="p-4 flex flex-col gap-3">
        {/* Title */}
        <div className="h-5 bg-surface-700/50 rounded-lg w-3/4" />
        
        {/* Description */}
        <div className="space-y-2">
          <div className="h-3 bg-surface-700/30 rounded w-full" />
          <div className="h-3 bg-surface-700/30 rounded w-2/3" />
        </div>

        {/* Tags */}
        <div className="flex gap-2">
          <div className="h-5 w-16 bg-surface-700/30 rounded-full" />
          <div className="h-5 w-14 bg-surface-700/30 rounded-full" />
          <div className="h-5 w-12 bg-surface-700/30 rounded-full" />
        </div>

        {/* Meta */}
        <div className="flex gap-3 mt-auto">
          <div className="h-3 w-20 bg-surface-700/30 rounded" />
          <div className="h-3 w-16 bg-surface-700/30 rounded" />
        </div>
      </div>
    </div>
  )
}


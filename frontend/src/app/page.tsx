'use client'

import { useState } from 'react'
import { motion } from 'framer-motion'
import { Search, Upload, Sparkles, Play, TrendingUp, Clock } from 'lucide-react'
import { Navbar } from '@/components/layout/navbar'
import { SearchBar } from '@/components/search/search-bar'
import { VideoGrid } from '@/components/video/video-grid'
import { FeatureCard } from '@/components/ui/feature-card'
import { useVideos } from '@/hooks/use-videos'

const features = [
  {
    icon: Search,
    title: 'Semantic Search',
    description: 'Search videos using natural language. Find content by describing what you see, hear, or remember.',
  },
  {
    icon: Sparkles,
    title: 'AI Understanding',
    description: 'Deep multimodal analysis of video, audio, and text for unprecedented content discovery.',
  },
  {
    icon: Play,
    title: 'Smart Segments',
    description: 'Jump directly to the moment you\'re looking for with intelligent scene detection.',
  },
]

const trendingSearches = [
  'sunset timelapse',
  'cooking tutorial',
  'music performance',
  'nature documentary',
  'tech review',
]

export default function HomePage() {
  const [searchQuery, setSearchQuery] = useState('')
  const { videos, isLoading } = useVideos()

  return (
    <div className="min-h-screen">
      <Navbar />
      
      {/* Hero Section */}
      <section className="relative pt-32 pb-20 px-6 overflow-hidden">
        {/* Background effects */}
        <div className="absolute inset-0 -z-10">
          <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-primary-500/10 rounded-full blur-3xl" />
          <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-accent-500/10 rounded-full blur-3xl" />
        </div>

        <div className="max-w-6xl mx-auto text-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
          >
            <h1 className="text-5xl md:text-7xl font-display font-bold mb-6 tracking-tight">
              <span className="gradient-text">VideoLens</span>
              <span className="text-surface-100"> AI</span>
            </h1>
            <p className="text-xl md:text-2xl text-surface-300 max-w-3xl mx-auto mb-12 text-balance">
              Discover videos like never before. Search with natural language, 
              find moments by description, and explore content through AI-powered understanding.
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            className="max-w-3xl mx-auto mb-8"
          >
            <SearchBar
              value={searchQuery}
              onChange={setSearchQuery}
              onSearch={() => console.log('Search:', searchQuery)}
            />
          </motion.div>

          {/* Trending searches */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            className="flex flex-wrap items-center justify-center gap-3"
          >
            <span className="flex items-center gap-2 text-surface-400 text-sm">
              <TrendingUp className="w-4 h-4" />
              Trending:
            </span>
            {trendingSearches.map((term, index) => (
              <button
                key={term}
                onClick={() => setSearchQuery(term)}
                className="px-3 py-1.5 text-sm bg-surface-800/50 hover:bg-surface-700/50 
                         border border-surface-700/50 hover:border-surface-600/50
                         rounded-full text-surface-300 hover:text-surface-100
                         transition-all duration-200"
                style={{ animationDelay: `${index * 100}ms` }}
              >
                {term}
              </button>
            ))}
          </motion.div>
        </div>
      </section>

      {/* Features Section */}
      <section className="py-20 px-6">
        <div className="max-w-6xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="text-center mb-16"
          >
            <h2 className="text-3xl md:text-4xl font-display font-bold mb-4">
              Powered by <span className="gradient-text">Multimodal AI</span>
            </h2>
            <p className="text-surface-400 text-lg max-w-2xl mx-auto">
              Our advanced AI understands video content across visual, audio, and text modalities
              for the most accurate search results.
            </p>
          </motion.div>

          <div className="grid md:grid-cols-3 gap-6">
            {features.map((feature, index) => (
              <motion.div
                key={feature.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
              >
                <FeatureCard {...feature} />
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Recent Videos Section */}
      <section className="py-20 px-6">
        <div className="max-w-7xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="flex items-center justify-between mb-10"
          >
            <div>
              <h2 className="text-2xl md:text-3xl font-display font-bold mb-2">
                Recent Videos
              </h2>
              <p className="text-surface-400">
                Explore the latest uploads in our library
              </p>
            </div>
            <button className="btn-secondary text-sm">
              <Clock className="w-4 h-4 mr-2" />
              View All
            </button>
          </motion.div>

          <VideoGrid videos={videos} isLoading={isLoading} />
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 px-6">
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          whileInView={{ opacity: 1, scale: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 0.6 }}
          className="max-w-4xl mx-auto"
        >
          <div className="relative overflow-hidden rounded-3xl p-10 md:p-16 text-center
                        bg-gradient-to-br from-primary-900/50 via-surface-900/50 to-accent-900/50
                        border border-surface-700/50">
            {/* Glow effects */}
            <div className="absolute top-0 left-1/2 -translate-x-1/2 w-1/2 h-px 
                          bg-gradient-to-r from-transparent via-primary-400/50 to-transparent" />
            <div className="absolute bottom-0 left-1/2 -translate-x-1/2 w-1/2 h-px 
                          bg-gradient-to-r from-transparent via-accent-400/50 to-transparent" />
            
            <Upload className="w-12 h-12 text-primary-400 mx-auto mb-6" />
            <h2 className="text-3xl md:text-4xl font-display font-bold mb-4">
              Upload Your Videos
            </h2>
            <p className="text-surface-300 text-lg mb-8 max-w-xl mx-auto">
              Add your video content to the platform and let our AI make it 
              searchable and discoverable.
            </p>
            <div className="flex flex-col sm:flex-row gap-4 justify-center">
              <button className="btn-primary">
                <Upload className="w-5 h-5 mr-2" />
                Upload Video
              </button>
              <button className="btn-secondary">
                Learn More
              </button>
            </div>
          </div>
        </motion.div>
      </section>

      {/* Footer */}
      <footer className="border-t border-surface-800 py-12 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-primary-500 to-accent-500 flex items-center justify-center">
                <Play className="w-4 h-4 text-white" />
              </div>
              <span className="font-display font-bold text-lg">VideoLens AI</span>
            </div>
            <p className="text-surface-500 text-sm">
              © 2024 VideoLens AI. Powered by multimodal machine learning.
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}


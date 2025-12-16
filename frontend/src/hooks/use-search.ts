'use client'

import { useQuery, useInfiniteQuery } from '@tanstack/react-query'
import { searchApi } from '@/lib/api'

interface SearchParams {
  q: string
  page?: number
  limit?: number
  sort_by?: string
  duration_min?: number
  duration_max?: number
  has_speech?: boolean
  has_music?: boolean
  language?: string
  tags?: string
}

export function useSearch(params: SearchParams, enabled = true) {
  return useQuery({
    queryKey: ['search', params],
    queryFn: () => searchApi.text(params),
    enabled: enabled && !!params.q,
    staleTime: 30000,
  })
}

export function useInfiniteSearch(params: Omit<SearchParams, 'page'>) {
  return useInfiniteQuery({
    queryKey: ['infinite-search', params],
    queryFn: ({ pageParam = 1 }) => searchApi.text({ ...params, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (lastPage) => {
      const currentPage = lastPage.page
      const totalPages = lastPage.total_pages
      return currentPage < totalPages ? currentPage + 1 : undefined
    },
    enabled: !!params.q,
  })
}

export function useMultimodalSearch(data: {
  text_query?: string
  image_data?: string
  audio_features?: Record<string, unknown>
  weights?: { text: number; visual: number; audio: number }
  page?: number
  limit?: number
}, enabled = true) {
  return useQuery({
    queryKey: ['multimodal-search', data],
    queryFn: () => searchApi.multimodal(data),
    enabled: enabled && !!(data.text_query || data.image_data || data.audio_features),
    staleTime: 30000,
  })
}

export function useSimilarVideos(videoId: string, params?: {
  modality?: string
  threshold?: number
  limit?: number
}) {
  return useQuery({
    queryKey: ['similar-videos', videoId, params],
    queryFn: () => searchApi.similar(videoId, params),
    enabled: !!videoId,
    staleTime: 60000,
  })
}

export function useAutocomplete(query: string, limit = 10) {
  return useQuery({
    queryKey: ['autocomplete', query],
    queryFn: () => searchApi.autocomplete(query, limit),
    enabled: query.length >= 2,
    staleTime: 10000,
  })
}

export function useTrendingSearches(limit = 10) {
  return useQuery({
    queryKey: ['trending-searches'],
    queryFn: () => searchApi.trending(limit),
    staleTime: 300000, // 5 minutes
  })
}

export function useSearchHistory(limit = 20) {
  return useQuery({
    queryKey: ['search-history'],
    queryFn: () => searchApi.history(limit),
    staleTime: 60000,
  })
}


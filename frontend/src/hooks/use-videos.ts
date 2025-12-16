'use client'

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { videosApi } from '@/lib/api'
import toast from 'react-hot-toast'

export function useVideos(params?: { skip?: number; limit?: number; include_public?: boolean }) {
  return useQuery({
    queryKey: ['videos', params],
    queryFn: () => videosApi.list(params),
    select: (data) => ({
      videos: data || [],
      isLoading: false,
    }),
    placeholderData: { videos: [], isLoading: true },
  })
}

export function useVideo(id: string) {
  return useQuery({
    queryKey: ['video', id],
    queryFn: () => videosApi.get(id),
    enabled: !!id,
  })
}

export function useVideoStatus(id: string) {
  return useQuery({
    queryKey: ['video-status', id],
    queryFn: () => videosApi.getStatus(id),
    enabled: !!id,
    refetchInterval: (data) => {
      // Poll every 2 seconds while processing
      if (data?.status && !['completed', 'failed'].includes(data.status)) {
        return 2000
      }
      return false
    },
  })
}

export function useUploadVideo() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async ({ 
      formData, 
      onProgress 
    }: { 
      formData: FormData
      onProgress?: (progress: number) => void 
    }) => {
      return videosApi.upload(formData, onProgress)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['videos'] })
      toast.success('Video uploaded successfully!')
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to upload video')
    },
  })
}

export function useUpdateVideo() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ 
      id, 
      data 
    }: { 
      id: string
      data: { title?: string; description?: string; tags?: string[]; is_public?: boolean } 
    }) => {
      return videosApi.update(id, data)
    },
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['video', variables.id] })
      queryClient.invalidateQueries({ queryKey: ['videos'] })
      toast.success('Video updated successfully!')
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to update video')
    },
  })
}

export function useDeleteVideo() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => videosApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['videos'] })
      toast.success('Video deleted successfully!')
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to delete video')
    },
  })
}

export function useReprocessVideo() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => videosApi.reprocess(id),
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ['video', id] })
      queryClient.invalidateQueries({ queryKey: ['video-status', id] })
      toast.success('Video reprocessing started!')
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to reprocess video')
    },
  })
}


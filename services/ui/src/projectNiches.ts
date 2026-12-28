import { useEffect, useState } from 'react'
import { apiRequest } from './api'

export function useProjectNiches() {
  const [options, setOptions] = useState<{value:string;label:string}[]>([])
  const [status, setStatus] = useState('Checking for supported niches…')
  useEffect(() => {
    const controller = new AbortController()
    apiRequest<{niches: {id:string;name:string}[]}>('/discover/niches', {signal:controller.signal})
      .then(data => {
        const choices = (data.niches || []).map(n => ({value:n.id,label:n.name}))
        setOptions(choices)
        setStatus(choices.length ? '' : 'No niches have enough cited requests yet. You can still search the snapshot above.')
      })
      .catch(() => { if (!controller.signal.aborted) setStatus('Niche data is unavailable. Reopen Discover to retry or search above.') })
    return () => controller.abort()
  }, [])
  return {options,status}
}

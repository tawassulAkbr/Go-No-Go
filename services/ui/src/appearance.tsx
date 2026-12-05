import { createContext, useContext } from 'react'
import { useReducedMotion } from 'motion/react'

export const ReducedMotionContext = createContext(false)

export function useAppReducedMotion() {
  const devicePreference = useReducedMotion()
  const appPreference = useContext(ReducedMotionContext)
  return Boolean(devicePreference) || appPreference
}

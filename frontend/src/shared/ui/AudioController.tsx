/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { Volume2, VolumeX } from 'lucide-react'

const AMBIENT_AUDIO_SRC = '/ambient-music.mp3'
const AMBIENT_VOLUME = 0.4

interface AudioContextValue {
  soundOn: boolean
  toggleSound: () => void
  enableSound: () => void
}

const AudioContext = createContext<AudioContextValue | null>(null)

interface AudioProviderProps {
  children: ReactNode
}

export function AudioProvider({ children }: AudioProviderProps) {
  const audioRef = useRef<HTMLAudioElement>(null)
  const [soundOn, setSoundOn] = useState(false)

  const play = useCallback(() => {
    const audio = audioRef.current
    if (!audio) return

    audio.muted = false
    audio.volume = AMBIENT_VOLUME
    if (audio.readyState === 0) {
      audio.load()
    }

    const playPromise = audio.play()
    if (playPromise && typeof playPromise.then === 'function') {
      playPromise.then(() => setSoundOn(true)).catch(() => setSoundOn(false))
    } else {
      setSoundOn(true)
    }
  }, [])

  const pause = useCallback(() => {
    const audio = audioRef.current
    if (!audio) return
    audio.pause()
    setSoundOn(false)
  }, [])

  const toggleSound = useCallback(() => {
    if (soundOn) {
      pause()
    } else {
      play()
    }
  }, [soundOn, play, pause])

  const enableSound = useCallback(() => {
    if (!soundOn) play()
  }, [soundOn, play])

  const value = useMemo(
    () => ({ soundOn, toggleSound, enableSound }),
    [soundOn, toggleSound, enableSound],
  )

  return (
    <AudioContext.Provider value={value}>
      {children}
      <audio ref={audioRef} src={AMBIENT_AUDIO_SRC} loop preload="auto" aria-hidden="true" />
    </AudioContext.Provider>
  )
}

export function useAudio() {
  const context = useContext(AudioContext)
  if (!context) {
    throw new Error('useAudio debe usarse dentro de <AudioProvider>')
  }
  return context
}

interface AudioToggleButtonProps {
  className?: string
}

export function AudioToggleButton({ className = '' }: AudioToggleButtonProps) {
  const { soundOn, toggleSound } = useAudio()

  return (
    <button
      type="button"
      onClick={toggleSound}
      aria-pressed={soundOn}
      aria-label={soundOn ? 'Silenciar el sonido ambiental' : 'Activar el sonido ambiental'}
      title={soundOn ? 'Silenciar sonido' : 'Activar sonido'}
      className={`inline-flex h-11 w-11 items-center justify-center rounded-sm border border-orathum-stone/40 bg-orathum-stone/10 text-orathum-graphite/60 transition-colors duration-300 hover:border-orathum-copper hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory ${className}`}
    >
      {soundOn ? (
        <Volume2 className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
      ) : (
        <VolumeX className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
      )}
    </button>
  )
}

import { readSetting, saveSetting } from '../lib/storage'

// Ключ запам'ятованого пристрою. З ним 30 днів не питають код.
const storageKey = (account: string) => `bkDevice:${account.trim().toLowerCase()}`

export const readDevice = (account: string) => readSetting(storageKey(account))
export const saveDevice = (account: string, device: string) => saveSetting(storageKey(account), device)

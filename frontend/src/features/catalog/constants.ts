import type { StoreType } from '@/lib/types'

export const GENDER_OPTIONS = [
  { value: '', label: '—' },
  { value: 'men', label: 'Men' },
  { value: 'women', label: 'Women' },
  { value: 'kids', label: 'Kids' },
  { value: 'unisex', label: 'Unisex' },
]

/** Label and hint for the product `fabric` field. Shoe stores call it "Material". */
export function materialField(storeType: StoreType) {
  if (storeType === 'footwear') return { label: 'Material', placeholder: 'e.g. Leather, Rexine' }
  if (storeType === 'both') return { label: 'Fabric / Material', placeholder: 'e.g. Cotton, Leather' }
  return { label: 'Fabric', placeholder: 'e.g. Cotton, Lawn' }
}

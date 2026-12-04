import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Brand, Category, Color, Paginated, Product, SizeSet, Unit, Variant } from '@/lib/types'

export const catalogKeys = {
  units: ['catalog', 'units'] as const,
  sizeSets: ['catalog', 'size-sets'] as const,
  colors: ['catalog', 'colors'] as const,
  categories: ['catalog', 'categories'] as const,
  brands: ['catalog', 'brands'] as const,
  products: ['catalog', 'products'] as const,
  product: (id: number) => ['catalog', 'product', id] as const,
  variants: ['catalog', 'variants'] as const,
}

// ---------------------------------------------------------------- setup lists

export type SetupKind = 'units' | 'size-sets' | 'colors' | 'categories' | 'brands'

const SETUP_KEY: Record<SetupKind, readonly string[]> = {
  units: catalogKeys.units,
  'size-sets': catalogKeys.sizeSets,
  colors: catalogKeys.colors,
  categories: catalogKeys.categories,
  brands: catalogKeys.brands,
}

function setupList<T>(kind: SetupKind) {
  return () => api.get<T[]>(`/catalog/${kind}/`)
}

export const useUnits = () => useQuery({ queryKey: catalogKeys.units, queryFn: setupList<Unit>('units') })
export const useSizeSets = () =>
  useQuery({ queryKey: catalogKeys.sizeSets, queryFn: setupList<SizeSet>('size-sets') })
export const useColors = () => useQuery({ queryKey: catalogKeys.colors, queryFn: setupList<Color>('colors') })
export const useCategories = () =>
  useQuery({ queryKey: catalogKeys.categories, queryFn: setupList<Category>('categories') })
export const useBrands = () => useQuery({ queryKey: catalogKeys.brands, queryFn: setupList<Brand>('brands') })

export function useSaveSetup(kind: SetupKind) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: { id?: number } & Record<string, unknown>) =>
      id ? api.patch(`/catalog/${kind}/${id}/`, data) : api.post(`/catalog/${kind}/`, data),
    onSuccess: () => void client.invalidateQueries({ queryKey: SETUP_KEY[kind] }),
  })
}

// -------------------------------------------------------------------- products

export type ProductFilters = {
  q?: string
  category?: string
  brand?: string
  low_stock?: boolean
  cost_missing?: boolean
  is_active?: 'true' | 'false' | ''
  page?: number
}

export function useProducts(filters: ProductFilters) {
  return useQuery({
    queryKey: [...catalogKeys.products, filters],
    queryFn: () =>
      api.get<Paginated<Product>>('/catalog/products/', {
        query: {
          q: filters.q,
          category: filters.category,
          brand: filters.brand,
          low_stock: filters.low_stock ? 'true' : undefined,
          cost_missing: filters.cost_missing ? 'true' : undefined,
          is_active: filters.is_active,
          page: filters.page,
        },
      }),
    placeholderData: keepPreviousData,
  })
}

export function useProduct(id: number) {
  return useQuery({
    queryKey: catalogKeys.product(id),
    queryFn: () => api.get<Product>(`/catalog/products/${id}/`),
  })
}

export type VariantRow = {
  size: string
  color: string
  quantity?: string
  sale_price?: string | null
  cost_price?: string | null
  barcode?: string
}

export type ProductInput = {
  name: string
  article_no?: string
  category?: number | null
  brand?: number | null
  unit?: number | null
  gender?: string
  fabric?: string
  season?: string
  sale_price: string
  cost_price?: string | null
  description?: string
  variants?: VariantRow[]
  is_active?: boolean
}

function useProductMutation<TVars>(fn: (vars: TVars) => Promise<Product>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (product) => {
      client.setQueryData(catalogKeys.product(product.id), product)
      void client.invalidateQueries({ queryKey: catalogKeys.products })
      void client.invalidateQueries({ queryKey: catalogKeys.colors })
      void client.invalidateQueries({ queryKey: ['stock'] })
    },
  })
}

export const useCreateProduct = () =>
  useProductMutation((data: ProductInput) => api.post<Product>('/catalog/products/', data))

export const useUpdateProduct = () =>
  useProductMutation(({ id, ...data }: Partial<ProductInput> & { id: number }) =>
    api.patch<Product>(`/catalog/products/${id}/`, data),
  )

export const useAddVariants = () =>
  useProductMutation(({ id, variants }: { id: number; variants: VariantRow[] }) =>
    api.post<Product>(`/catalog/products/${id}/add-variants/`, { variants }),
  )

export type VariantInput = Partial<
  Pick<Variant, 'sku' | 'barcode' | 'sale_price' | 'cost_price' | 'low_stock_level' | 'is_active'>
>

export function useUpdateVariant(productId: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: VariantInput & { id: number }) =>
      api.patch<Variant>(`/catalog/variants/${id}/`, data),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: catalogKeys.product(productId) })
      void client.invalidateQueries({ queryKey: catalogKeys.products })
    },
  })
}

/** Search active variants by name, article, SKU or barcode (for stock forms). */
export function useVariantSearch(term: string) {
  const q = term.trim()
  return useQuery({
    queryKey: [...catalogKeys.variants, q],
    queryFn: () =>
      api.get<Paginated<Variant & { product_name?: string }>>('/inventory/stock/', {
        query: { q, page_size: 12 },
      }),
    enabled: q.length >= 2,
    staleTime: 10_000,
  })
}

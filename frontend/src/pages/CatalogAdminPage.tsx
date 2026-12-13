import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { DIETARY_LABEL, api, unitPrice } from "../api";
import type { Category, MenuItem } from "../types";
import { DietaryMark, ErrorNote, Field } from "../ui";

const categorySchema = z.object({
  name: z.string().trim().min(1, "Enter a category name.").max(80),
  display_order: z.number({ invalid_type_error: "Enter an order." }).int(),
});

const itemSchema = z.object({
  category_id: z.number({ invalid_type_error: "Choose a category." }).int().positive("Choose a category."),
  name: z.string().trim().min(1, "Enter a dish name.").max(120),
  description: z.string().max(400),
  dietary: z.enum(["veg", "non_veg", "vegan"]),
  unit: z.enum(["plate", "tray", "piece"]),
  price: z.number({ invalid_type_error: "Enter a price." }).int().min(0),
  min_quantity: z.number({ invalid_type_error: "Enter a minimum." }).int().min(1),
  min_guests: z.number({ invalid_type_error: "Enter a minimum." }).int().min(1),
  photo_url: z.string().max(500),
  display_order: z.number({ invalid_type_error: "Enter an order." }).int(),
  is_available: z.boolean(),
});

type CategoryValues = z.infer<typeof categorySchema>;
type ItemValues = z.infer<typeof itemSchema>;

const emptyItem: ItemValues = {
  category_id: 0,
  name: "",
  description: "",
  dietary: "veg",
  unit: "plate",
  price: 0,
  min_quantity: 1,
  min_guests: 1,
  photo_url: "",
  display_order: 0,
  is_available: true,
};

export default function CatalogAdminPage() {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<MenuItem | null>(null);
  const categories = useQuery({
    queryKey: ["admin-categories"],
    queryFn: () => api<Category[]>("/api/catalog/categories?include_inactive=true"),
  });
  const items = useQuery({
    queryKey: ["admin-items"],
    queryFn: () => api<MenuItem[]>("/api/catalog/items?include_unavailable=true"),
  });
  const categoryForm = useForm<CategoryValues>({
    resolver: zodResolver(categorySchema),
    defaultValues: { name: "", display_order: (categories.data?.length ?? 0) + 1 },
  });
  const itemForm = useForm<ItemValues>({
    resolver: zodResolver(itemSchema),
    defaultValues: emptyItem,
  });

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["admin-categories"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-items"] });
    await queryClient.invalidateQueries({ queryKey: ["categories"] });
    await queryClient.invalidateQueries({ queryKey: ["items"] });
  }

  const saveCategory = useMutation({
    mutationFn: (values: CategoryValues) =>
      api<Category>("/api/catalog/categories", { method: "POST", body: JSON.stringify(values) }),
    onSuccess: async () => {
      categoryForm.reset({ name: "", display_order: (categories.data?.length ?? 0) + 2 });
      await refresh();
    },
  });
  const toggleCategory = useMutation({
    mutationFn: (category: Category) =>
      api(`/api/catalog/categories/${category.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !category.is_active }),
      }),
    onSuccess: refresh,
  });
  const saveItem = useMutation({
    mutationFn: (values: ItemValues) => {
      const payload = { ...values, photo_url: values.photo_url.trim() || null };
      if (editing) {
        return api<MenuItem>(`/api/catalog/items/${editing.id}`, { method: "PATCH", body: JSON.stringify(payload) });
      }
      return api<MenuItem>("/api/catalog/items", { method: "POST", body: JSON.stringify(payload) });
    },
    onSuccess: async () => {
      setEditing(null);
      itemForm.reset(emptyItem);
      await refresh();
    },
  });
  const toggleItem = useMutation({
    mutationFn: (item: MenuItem) =>
      api(`/api/catalog/items/${item.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_available: !item.is_available }),
      }),
    onSuccess: refresh,
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl">Menu admin</h1>
        <p className="mt-1 text-sm text-ink/70">Add a category or dish, or hide one without deleting past bookings.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="ticket space-y-4 p-5">
          <h2 className="font-display text-2xl">Categories</h2>
          <ul className="space-y-2">
            {(categories.data ?? []).map((category) => (
              <li key={category.id} className="flex items-center justify-between gap-3 rounded-2xl border border-line px-3 py-2">
                <span className={category.is_active ? "" : "text-ink/50"}>
                  {category.name}
                  {category.is_active ? "" : " · hidden"}
                </span>
                <button type="button" className="btn-ghost px-3 py-1.5" onClick={() => toggleCategory.mutate(category)}>
                  {category.is_active ? "Hide" : "Show"}
                </button>
              </li>
            ))}
          </ul>
          <form className="space-y-3" onSubmit={categoryForm.handleSubmit((values) => saveCategory.mutate(values))}>
            <Field label="New category" error={categoryForm.formState.errors.name?.message}>
              <input className="input" {...categoryForm.register("name")} />
            </Field>
            <Field label="Display order" error={categoryForm.formState.errors.display_order?.message}>
              <input className="input" type="number" {...categoryForm.register("display_order", { valueAsNumber: true })} />
            </Field>
            {saveCategory.isError ? (
              <ErrorNote>{saveCategory.error instanceof Error ? saveCategory.error.message : "Could not save."}</ErrorNote>
            ) : null}
            <button className="btn" type="submit" disabled={saveCategory.isPending}>
              Add category
            </button>
          </form>
        </section>

        <section className="ticket space-y-4 p-5">
          <h2 className="font-display text-2xl">{editing ? `Edit ${editing.name}` : "New dish"}</h2>
          <form
            className="grid gap-3 sm:grid-cols-2"
            onSubmit={itemForm.handleSubmit((values) => saveItem.mutate(values))}
          >
            <Field label="Category" error={itemForm.formState.errors.category_id?.message}>
              <select className="input" {...itemForm.register("category_id", { valueAsNumber: true })}>
                <option value={0}>Choose</option>
                {(categories.data ?? []).map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Name" error={itemForm.formState.errors.name?.message}>
              <input className="input" {...itemForm.register("name")} />
            </Field>
            <div className="sm:col-span-2">
              <Field label="Description" error={itemForm.formState.errors.description?.message}>
                <input className="input" {...itemForm.register("description")} />
              </Field>
            </div>
            <Field label="Dietary" error={itemForm.formState.errors.dietary?.message}>
              <select className="input" {...itemForm.register("dietary")}>
                <option value="veg">Veg</option>
                <option value="non_veg">Non-veg</option>
                <option value="vegan">Vegan</option>
              </select>
            </Field>
            <Field label="Unit" error={itemForm.formState.errors.unit?.message}>
              <select className="input" {...itemForm.register("unit")}>
                <option value="plate">Plate</option>
                <option value="tray">Tray</option>
                <option value="piece">Piece</option>
              </select>
            </Field>
            <Field label="Price (₹)" error={itemForm.formState.errors.price?.message}>
              <input className="input" type="number" min={0} {...itemForm.register("price", { valueAsNumber: true })} />
            </Field>
            <Field label="Min quantity" error={itemForm.formState.errors.min_quantity?.message}>
              <input className="input" type="number" min={1} {...itemForm.register("min_quantity", { valueAsNumber: true })} />
            </Field>
            <Field label="Min guests" error={itemForm.formState.errors.min_guests?.message}>
              <input className="input" type="number" min={1} {...itemForm.register("min_guests", { valueAsNumber: true })} />
            </Field>
            <Field label="Display order" error={itemForm.formState.errors.display_order?.message}>
              <input className="input" type="number" {...itemForm.register("display_order", { valueAsNumber: true })} />
            </Field>
            <div className="sm:col-span-2">
              <Field label="Photo URL" error={itemForm.formState.errors.photo_url?.message}>
                <input className="input" placeholder="https://" {...itemForm.register("photo_url")} />
              </Field>
            </div>
            <label className="flex items-center gap-2 text-sm sm:col-span-2">
              <input type="checkbox" {...itemForm.register("is_available")} />
              Available on the public menu
            </label>
            {saveItem.isError ? (
              <div className="sm:col-span-2">
                <ErrorNote>{saveItem.error instanceof Error ? saveItem.error.message : "Could not save the dish."}</ErrorNote>
              </div>
            ) : null}
            <div className="flex gap-2 sm:col-span-2">
              <button className="btn" type="submit" disabled={saveItem.isPending}>
                {editing ? "Save dish" : "Add dish"}
              </button>
              {editing ? (
                <button
                  className="btn-ghost"
                  type="button"
                  onClick={() => {
                    setEditing(null);
                    itemForm.reset(emptyItem);
                  }}
                >
                  Cancel edit
                </button>
              ) : null}
            </div>
          </form>
        </section>
      </div>

      <section className="space-y-2">
        <h2 className="font-display text-2xl">Dishes</h2>
        {(items.data ?? []).map((item) => (
          <article key={item.id} className="ticket flex flex-wrap items-center gap-3 p-3">
            <div className="min-w-0 flex-1">
              <p className="flex items-center gap-2 font-medium">
                <DietaryMark dietary={item.dietary} />
                {item.name}
                {item.is_available ? "" : <span className="text-xs text-ink/50">Hidden</span>}
              </p>
              <p className="text-xs text-ink/60">
                {item.category_name} · {DIETARY_LABEL[item.dietary]} · {unitPrice(item.price, item.unit)}
              </p>
            </div>
            <button
              type="button"
              className="btn-ghost px-3 py-1.5"
              onClick={() => {
                setEditing(item);
                itemForm.reset({
                  category_id: item.category_id,
                  name: item.name,
                  description: item.description,
                  dietary: item.dietary,
                  unit: item.unit,
                  price: item.price,
                  min_quantity: item.min_quantity,
                  min_guests: item.min_guests,
                  photo_url: item.photo_url ?? "",
                  display_order: item.display_order,
                  is_available: item.is_available,
                });
              }}
            >
              Edit
            </button>
            <button type="button" className="btn-ghost px-3 py-1.5" onClick={() => toggleItem.mutate(item)}>
              {item.is_available ? "Hide" : "Show"}
            </button>
          </article>
        ))}
      </section>
    </div>
  );
}

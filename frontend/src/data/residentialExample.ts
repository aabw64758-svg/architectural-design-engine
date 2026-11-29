import type { Requirements } from "../services/api";

export const residentialExample: { name: string; requirements: Requirements; costRate: string; costSource: string } = {
  name: "فيلا تعليمية",
  requirements: {
    site: { width: "18", depth: "22", main_facade: "east" },
    building_type: "villa",
    floor_count: 3,
    rooms: [
      { room_type: "غرفة نوم", count: 5, min_area_m2: "12", target_area_m2: "16", floor: null },
      { room_type: "حمام", count: 3, min_area_m2: "5", target_area_m2: "7", floor: null },
      { room_type: "مطبخ", count: 1, min_area_m2: "12", target_area_m2: "16", floor: 0 },
      { room_type: "صالة", count: 1, min_area_m2: "20", target_area_m2: "26", floor: 0 },
      { room_type: "غرفة دراسة", count: 1, min_area_m2: "11", target_area_m2: "15", floor: 2 },
    ],
    budget: { amount: "50000000", currency: "YER" },
    min_room_counts: [],
  },
  costRate: "95000",
  costSource: "معامل تجريبي للمثال السكني",
};

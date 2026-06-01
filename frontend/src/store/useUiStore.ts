import { create } from "zustand";

type UiState = {
  selectedBacktestId: number | null;
  setSelectedBacktestId: (id: number | null) => void;
};

export const useUiStore = create<UiState>((set) => ({
  selectedBacktestId: null,
  setSelectedBacktestId: (id) => set({ selectedBacktestId: id }),
}));


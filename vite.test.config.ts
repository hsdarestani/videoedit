import {defineConfig} from 'vitest/config';
import react from '@vitejs/plugin-react';
export default defineConfig({plugins:[react()],test:{environment:'jsdom',include:['src/**/*.test.tsx'],testTimeout:60000,hookTimeout:60000,restoreMocks:true}});

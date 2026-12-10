import assert from 'node:assert/strict';
import test from 'node:test';
import { categoryLabel, formatTime, severityBadgeClass, statusBadgeClass } from './format.ts';

test('categoryLabel maps all supply categories', () => {
  assert.equal(categoryLabel('drinking_water'), 'Drinking Water');
  assert.equal(categoryLabel('food_packets'), 'Food Packets');
  assert.equal(categoryLabel('medical_kits'), 'Medical Kits');
  assert.equal(categoryLabel('emergency_medicines'), 'Emergency Meds');
  assert.equal(categoryLabel('blankets'), 'Blankets');
  assert.equal(categoryLabel('fuel'), 'Relief Fuel');
  assert.equal(categoryLabel('unknown_cat'), 'unknown_cat');
});

test('formatTime handles null, empty, and ISO timestamps cleanly', () => {
  assert.equal(formatTime(null), '—');
  assert.equal(formatTime(undefined), '—');
  assert.equal(formatTime(''), '—');
  const formatted = formatTime('2026-12-10T10:30:00Z');
  assert.equal(typeof formatted, 'string');
  assert.ok(formatted.length > 0);
});

test('severityBadgeClass returns high-contrast light peach/semantic classes', () => {
  assert.match(severityBadgeClass('CRITICAL'), /bg-rose-100/);
  assert.match(severityBadgeClass('HIGH'), /bg-orange-100/);
  assert.match(severityBadgeClass('MEDIUM'), /bg-amber-100/);
  assert.match(severityBadgeClass('LOW'), /bg-emerald-100/);
});

test('statusBadgeClass handles fleet, order, and safety levels', () => {
  assert.match(statusBadgeClass('COMPLETED'), /bg-emerald-100/);
  assert.match(statusBadgeClass('EN_ROUTE'), /bg-orange-100/);
  assert.match(statusBadgeClass('PENDING_APPROVAL'), /bg-amber-100/);
  assert.match(statusBadgeClass('RED'), /bg-rose-100/);
  assert.match(statusBadgeClass('OTHER'), /bg-\[#FFF0E5\]/);
});

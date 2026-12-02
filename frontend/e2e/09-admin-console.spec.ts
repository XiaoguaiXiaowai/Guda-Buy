import { expect, test } from '@playwright/test'

import {
  ADMIN,
  API_BASE,
  BUYER,
  E2E_PRODUCT,
  OPERATOR,
  SUPPORT,
  apiLogin,
  bearer,
  uiLogin,
} from './helpers'

/**
 * C7 管理端 E2E 主链路（T7.4 / V7-5）：
 * 运营写操作可审计、客服只读、会员越权 403、导出可下载。
 * 依赖 `scripts/e2e-backend.sh` 准备的独立测试库与固定账号。
 */
test.describe('管理端加固', () => {
  test('运营上架商品后审计可追溯', async ({ page, browser, request }) => {
    const token = await apiLogin(request, OPERATOR)
    const list = await request.get(`${API_BASE}/admin/products/?search=${E2E_PRODUCT}`, {
      headers: bearer(token),
    })
    expect(list.ok()).toBeTruthy()
    const body = await list.json()
    const product = (body.results ?? body)[0]
    expect(product?.name, `未找到 E2E 商品：${E2E_PRODUCT}`).toBe(E2E_PRODUCT)

    // 先下架，确保页面出现“上架”按钮
    const unpublish = await request.post(
      `${API_BASE}/admin/products/${product.public_id}/unpublish/`,
      { headers: bearer(token) },
    )
    expect(unpublish.status()).toBe(200)

    await uiLogin(page, OPERATOR)
    await page.goto('/admin/products')

    const row = page.getByRole('row', { name: new RegExp(E2E_PRODUCT) })
    await expect(row).toBeVisible()
    await row.getByRole('button', { name: '上架' }).click()
    await expect(page.getByText('商品已上架')).toBeVisible()
    await expect(row.getByText('在售')).toBeVisible()

    // 审计仅管理员可见，使用独立上下文避免覆盖运营登录态
    const origin = new URL(page.url()).origin
    const adminContext = await browser.newContext({ baseURL: origin })
    const adminPage = await adminContext.newPage()
    await uiLogin(adminPage, ADMIN)
    await adminPage.goto('/admin/audit-logs')
    await expect(
      adminPage.getByRole('cell', { name: 'catalog.product.publish' }).first(),
    ).toBeVisible()
    await adminContext.close()
  })

  test('客服在订单页只读，且无法进入商品管理', async ({ page }) => {
    await uiLogin(page, SUPPORT)

    await page.goto('/admin/orders')
    await expect(page).not.toHaveURL(/\/admin\/403/)
    await expect(page.getByRole('heading', { name: '订单管理' })).toBeVisible()
    await expect(page.getByRole('button', { name: '发货' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '退款' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: /批量发货/ })).toHaveCount(0)

    // 客服无 catalog.view_product，直接访问被守卫拦到 403
    await page.goto('/admin/products')
    await expect(page).toHaveURL(/\/admin\/403/)
  })

  test('普通会员访问管理端被拦截到 403', async ({ page }) => {
    await uiLogin(page, BUYER)
    await page.goto('/admin/dashboard')

    await expect(page).toHaveURL(/\/admin\/403/)
    await expect(page.getByText('当前账号没有访问该页面的权限')).toBeVisible()
  })

  test('运营导出商品 CSV 可直接下载', async ({ page }) => {
    await uiLogin(page, OPERATOR)
    await page.goto('/admin/products')
    await expect(page.getByRole('heading', { name: '商品管理' })).toBeVisible()

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: '导出 CSV' }).click(),
    ])

    expect(download.suggestedFilename()).toMatch(/\.csv$/i)
  })
})

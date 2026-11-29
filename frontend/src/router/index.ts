import { defineComponent, h } from 'vue'
import type { RouteRecordRaw } from 'vue-router'
import { createRouter, createWebHistory, RouterView } from 'vue-router'

import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'

/** 管理端父级占位：布局由 App.vue 按 meta.layout 切换，这里只负责渲染子路由。 */
const AdminShell = defineComponent({
  name: 'AdminShell',
  setup: () => () => h(RouterView),
})

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/front/HomeView.vue'),
    meta: { title: '首页' },
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/auth/LoginView.vue'),
    meta: { title: '登录', guestOnly: true },
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('@/views/auth/RegisterView.vue'),
    meta: { title: '注册', guestOnly: true },
  },
  {
    path: '/forgot-password',
    name: 'forgot-password',
    component: () => import('@/views/auth/ForgotPasswordView.vue'),
    meta: { title: '找回密码', guestOnly: true },
  },
  {
    path: '/reset-password',
    name: 'reset-password',
    component: () => import('@/views/auth/ResetPasswordView.vue'),
    meta: { title: '重置密码' },
  },
  {
    path: '/products',
    name: 'product-list',
    component: () => import('@/views/front/ProductListView.vue'),
    meta: { title: '商品' },
  },
  {
    path: '/category/:publicId',
    name: 'category-products',
    component: () => import('@/views/front/ProductListView.vue'),
    meta: { title: '分类商品' },
  },
  {
    path: '/product/:publicId',
    name: 'product-detail',
    component: () => import('@/views/front/ProductDetailView.vue'),
    meta: { title: '商品详情' },
  },
  {
    path: '/page/:slug',
    name: 'cms-page',
    component: () => import('@/views/front/CmsPageView.vue'),
    meta: { title: '内容页' },
  },
  {
    path: '/cart',
    name: 'cart',
    component: () => import('@/views/front/CartView.vue'),
    meta: { title: '购物车', requiresAuth: true },
  },
  {
    path: '/checkout',
    name: 'checkout',
    component: () => import('@/views/front/CheckoutView.vue'),
    meta: { title: '确认订单', requiresAuth: true },
  },
  {
    path: '/user/orders',
    name: 'user-orders',
    component: () => import('@/views/front/OrderListView.vue'),
    meta: { title: '我的订单', requiresAuth: true },
  },
  {
    path: '/user/orders/:orderNo',
    name: 'user-order-detail',
    component: () => import('@/views/front/OrderDetailView.vue'),
    meta: { title: '订单详情', requiresAuth: true },
  },
  {
    path: '/user/orders/:orderNo/review',
    name: 'user-order-review',
    component: () => import('@/views/front/ReviewFormView.vue'),
    meta: { title: '评价订单', requiresAuth: true },
  },
  {
    path: '/pay/:orderNo/result',
    name: 'payment-result',
    component: () => import('@/views/front/PaymentResultView.vue'),
    meta: { title: '支付结果', requiresAuth: true },
  },
  {
    path: '/pay/:orderNo',
    name: 'payment',
    component: () => import('@/views/front/PaymentView.vue'),
    meta: { title: '收银台', requiresAuth: true },
  },
  {
    path: '/support',
    name: 'support',
    component: () => import('@/views/front/SupportView.vue'),
    meta: { title: '在线客服', requiresAuth: true },
  },
  {
    path: '/user',
    redirect: '/user/profile',
  },
  {
    path: '/user/profile',
    name: 'user-profile',
    component: () => import('@/views/user/ProfileView.vue'),
    meta: { title: '个人资料', requiresAuth: true },
  },
  {
    path: '/user/addresses',
    name: 'user-addresses',
    component: () => import('@/views/user/AddressListView.vue'),
    meta: { title: '收货地址', requiresAuth: true },
  },
  {
    path: '/user/coupons',
    name: 'user-coupons',
    component: () => import('@/views/user/CouponListView.vue'),
    meta: { title: '我的优惠券', requiresAuth: true },
  },
  {
    path: '/user/transactions',
    name: 'user-transactions',
    component: () => import('@/views/user/TransactionView.vue'),
    meta: { title: '交易记录', requiresAuth: true },
  },
  {
    path: '/user/notifications',
    name: 'user-notifications',
    component: () => import('@/views/user/NotificationListView.vue'),
    meta: { title: '消息中心', requiresAuth: true },
  },
  {
    path: '/admin',
    component: AdminShell,
    redirect: '/admin/dashboard',
    meta: { requiresAuth: true, layout: 'admin', console: true },
    children: [
      {
        path: 'dashboard',
        name: 'admin-dashboard',
        component: () => import('@/views/admin/AdminDashboardView.vue'),
        meta: { title: '仪表盘', permission: 'console.view_dashboard' },
      },
      {
        path: 'orders',
        name: 'admin-orders',
        component: () => import('@/views/admin/AdminOrderListView.vue'),
        meta: { title: '订单管理', permission: 'orders.view_all_order' },
      },
      {
        path: 'orders/:orderNo',
        name: 'admin-order-detail',
        component: () => import('@/views/admin/AdminOrderDetailView.vue'),
        meta: { title: '订单详情', permission: 'orders.view_all_order' },
      },
      {
        path: 'payments',
        name: 'admin-payments',
        component: () => import('@/views/admin/AdminPaymentListView.vue'),
        meta: { title: '支付流水', permission: 'payments.view_payment' },
      },
      {
        path: 'categories',
        name: 'admin-categories',
        component: () => import('@/views/admin/AdminCategoryView.vue'),
        meta: { title: '分类管理', permission: 'catalog.view_category' },
      },
      {
        path: 'products',
        name: 'admin-products',
        component: () => import('@/views/admin/AdminProductListView.vue'),
        meta: { title: '商品管理', permission: 'catalog.view_product' },
      },
      {
        path: 'products/new',
        name: 'admin-product-create',
        component: () => import('@/views/admin/AdminProductEditView.vue'),
        meta: { title: '新建商品', permission: 'catalog.add_product' },
      },
      {
        path: 'products/:publicId/edit',
        name: 'admin-product-edit',
        component: () => import('@/views/admin/AdminProductEditView.vue'),
        meta: { title: '编辑商品', permission: 'catalog.change_product' },
      },
      {
        path: 'cms',
        name: 'admin-cms',
        component: () => import('@/views/admin/AdminCmsView.vue'),
        meta: { title: '内容运营', permission: 'cms.view_page' },
      },
      {
        path: 'coupons',
        name: 'admin-coupons',
        component: () => import('@/views/admin/AdminCouponView.vue'),
        meta: { title: '优惠券管理', permission: 'coupons.view_coupon' },
      },
      {
        path: 'reviews',
        name: 'admin-reviews',
        component: () => import('@/views/admin/AdminReviewView.vue'),
        meta: { title: '评价审核', permission: 'reviews.view_review' },
      },
      {
        path: 'support',
        name: 'admin-support',
        component: () => import('@/views/admin/AdminSupportView.vue'),
        meta: { title: '客服工作台', permission: 'support.view_conversation' },
      },
      {
        path: 'audit-logs',
        name: 'admin-audit-logs',
        component: () => import('@/views/admin/AdminAuditLogView.vue'),
        meta: { title: '审计日志', permission: 'console.view_auditlog' },
      },
      {
        path: 'users',
        name: 'admin-users',
        component: () => import('@/views/admin/AdminUserListView.vue'),
        meta: { title: '用户管理', permission: 'accounts.view_user' },
      },
      {
        path: 'roles',
        name: 'admin-roles',
        component: () => import('@/views/admin/AdminRoleView.vue'),
        meta: { title: '角色权限', permission: 'accounts.change_user_role' },
      },
      {
        path: '403',
        name: 'admin-forbidden',
        component: () => import('@/views/admin/AdminForbiddenView.vue'),
        meta: { title: '无访问权限' },
      },
      {
        path: ':pathMatch(.*)*',
        redirect: '/admin/dashboard',
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/front/NotFoundView.vue'),
    meta: { title: '页面不存在' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()

  if (to.meta.requiresAuth) {
    const ready = await auth.ensureSession()
    if (!ready) {
      return { name: 'login', query: { redirect: to.fullPath } }
    }
  }

  if (to.meta.guestOnly && auth.isAuthenticated) {
    const roles = auth.user?.roles ?? []
    const isConsoleRole = roles.some((role) => ['admin', 'operator', 'support'].includes(role))
    return isConsoleRole ? { name: 'admin-dashboard' } : { name: 'user-profile' }
  }

  if (to.meta.layout === 'admin') {
    if (to.name === 'admin-forbidden') {
      return true
    }
    const admin = useAdminStore()
    try {
      await admin.ensureSnapshot()
    } catch {
      return { name: 'admin-forbidden' }
    }
    if (!admin.isConsoleUser) {
      return { name: 'admin-forbidden' }
    }
    const permission = typeof to.meta.permission === 'string' ? to.meta.permission : undefined
    if (permission && !admin.can(permission)) {
      return { name: 'admin-forbidden' }
    }
  }

  return true
})

router.afterEach((to) => {
  const title = to.meta.title
  document.title = title ? `${String(title)} · GUDA 商城` : 'GUDA 商城'
})

export default router

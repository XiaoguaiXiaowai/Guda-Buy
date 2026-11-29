export interface AdminMenu {
  key: string
  title: string
  path: string
  icon: string | null
  permission: string | null
  children: AdminMenu[]
}

export interface AdminSnapshotUser {
  public_id: string
  nickname: string
  email: string
  roles: string[]
}

export interface AdminSnapshot {
  user: AdminSnapshotUser
  permissions: string[]
  menus: AdminMenu[]
}

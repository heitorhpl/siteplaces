# Emergent Auth Testing Playbook — Places CMS

Single-admin whitelist: `pedrohenrique@agenciaplaces.com.br`

## Manual cookie injection for testing
```
mongosh --eval "
use('test_database');
db.cms_users.insertOne({
  user_id: 'test-admin-' + Date.now(),
  email: 'pedrohenrique@agenciaplaces.com.br',
  name: 'Pedro Henrique',
  picture: 'https://via.placeholder.com/150',
  is_admin: true,
  created_at: new Date()
});
var token = 'test_admin_session_' + Date.now();
db.cms_sessions.insertOne({
  session_token: token,
  email: 'pedrohenrique@agenciaplaces.com.br',
  expires_at: new Date(Date.now() + 7*24*60*60*1000),
  created_at: new Date()
});
print('Token: ' + token);
"
```

## Test backend
```
curl -X GET https://places-legacy-site.preview.emergentagent.com/api/auth/me \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Browser
```
page.context.add_cookies([{
  "name": "session_token",
  "value": "YOUR_TOKEN",
  "domain": "places-legacy-site.preview.emergentagent.com",
  "path": "/", "httpOnly": true, "secure": true, "sameSite": "None"
}])
page.goto("https://places-legacy-site.preview.emergentagent.com/admin")
```

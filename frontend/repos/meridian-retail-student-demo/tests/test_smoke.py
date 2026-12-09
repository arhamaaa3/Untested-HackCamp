def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_login_and_list_products(client):
    login = client.post("/api/auth/login", json={"username": "alice", "password": "password"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert token

    products = client.get("/api/products/")
    assert products.status_code == 200
    assert isinstance(products.json(), list)


def test_search_returns_results(client):
    response = client.get("/api/search/products", params={"q": "lamp"})
    assert response.status_code == 200
    assert len(response.json()) >= 1

import json
import random
import argparse

services = {
    "Auth Service": {"db": "PostgreSQL", "cache": "Redis", "desc": "manage user credentials, RBAC roles, and token generation", "down_impact": "users cannot login or register, but API Gateway continues to validate existing cached tokens until they expire", "deps": ["PostgreSQL", "Redis", "Loki"]},
    "Catalog Service": {"db": "MongoDB", "cache": "Redis", "desc": "manage product details, nested attributes, categories, and inventory display", "down_impact": "users cannot view product details; the API Gateway returns 503 for catalog routes", "deps": ["MongoDB", "Elasticsearch", "Loki", "Redis"]},
    "Order Management Service (OMS)": {"db": "PostgreSQL", "cache": "None", "desc": "orchestrate the entire checkout flow, order creation, and fulfillment lifecycle", "down_impact": "checkout is completely halted and users cannot place new orders", "deps": ["Inventory Service", "Payment Service", "Cart Service", "User Service", "Kafka", "PostgreSQL", "Loki"]},
    "Inventory Service": {"db": "PostgreSQL", "cache": "Redis", "desc": "manage precise stock keeping units (SKUs) and reserve stock during checkout", "down_impact": "the OMS cannot reserve stock, leading to cascading checkout failures", "deps": ["PostgreSQL", "Loki"]},
    "Payment Service": {"db": "PostgreSQL", "cache": "None", "desc": "process payment intents and interact with external payment gateways (like Stripe/Razorpay)", "down_impact": "orders cannot be paid for; the OMS must execute compensating transactions to unlock reserved inventory", "deps": ["PostgreSQL", "External Payment Gateway", "Loki"]},
    "Cart Service": {"db": "MongoDB", "cache": "Redis", "desc": "manage temporary shopping cart sessions across web and mobile", "down_impact": "users cannot add new items to their carts, completely blocking the top of the shopping funnel", "deps": ["Redis", "MongoDB", "Loki"]},
    "User Service": {"db": "PostgreSQL", "cache": "Redis", "desc": "manage user profiles, shipping addresses, and billing details", "down_impact": "users cannot update profiles, and OMS checkout fails if a user attempts to use a new address", "deps": ["PostgreSQL", "Loki"]},
    "Notification Service": {"db": "PostgreSQL", "cache": "None", "desc": "dispatch transactional emails, SMS, and push notifications via async events", "down_impact": "emails and SMS are delayed, but core order placement is unaffected because communication is asynchronous via Kafka", "deps": ["Kafka", "PostgreSQL", "Loki"]},
    "Review Service": {"db": "MongoDB", "cache": "Redis", "desc": "manage customer product reviews, ratings, and feedback", "down_impact": "product pages load without user reviews, but no critical purchasing flow is broken", "deps": ["MongoDB", "Loki"]},
    "Search Service": {"db": "Elasticsearch", "cache": "Redis", "desc": "provide full-text search, typo tolerance, and faceted filtering across the catalog", "down_impact": "the search bar returns errors, forcing users to browse manually via category trees", "deps": ["Elasticsearch", "Kafka", "Loki"]},
    "Pricing & Promo Service": {"db": "PostgreSQL", "cache": "Redis", "desc": "calculate dynamic pricing, apply coupon codes, and manage time-limited promotions", "down_impact": "products default to base MSRP prices without discounts, and coupon applications fail at checkout", "deps": ["PostgreSQL", "Redis", "Loki"]},
    "Recommendation Engine": {"db": "MongoDB", "cache": "Redis", "desc": "generate personalized product suggestions and 'frequently bought together' widgets", "down_impact": "personalized carousels fallback to generic 'Top Sellers' or disappear gracefully without breaking the page", "deps": ["Kafka (CDC streams)", "MongoDB", "Redis", "Loki"]},
    "Shipping & Logistics Service": {"db": "PostgreSQL", "cache": "None", "desc": "integrate with 3PL logistics partners to track shipments and estimate delivery times", "down_impact": "order tracking is temporarily unavailable and fulfillment estimation is degraded", "deps": ["PostgreSQL", "External Logistics API", "Loki"]},
    "Loyalty & Rewards Service": {"db": "PostgreSQL", "cache": "Redis", "desc": "manage user reward point ledgers and redemption logic", "down_impact": "users cannot view or redeem their loyalty points during checkout", "deps": ["PostgreSQL", "Loki"]},
    "API Gateway": {"db": "None", "cache": "Redis", "desc": "terminate SSL, route traffic, enforce rate limiting, and validate Auth tokens globally", "down_impact": "the entire platform goes offline as all ingress traffic is dropped", "deps": ["Redis", "Auth Service", "All Downstream Microservices", "Loki"]},
    "Fraud Detection Service": {"db": "PostgreSQL", "cache": "None", "desc": "analyze checkout patterns asynchronously to flag suspicious transactions", "down_impact": "orders are processed without immediate fraud scoring, relying on the Payment Service's built-in checks instead", "deps": ["Kafka", "PostgreSQL", "Loki"]},
    "Image Processing Service": {"db": "None", "cache": "None", "desc": "resize and optimize product images for CDN delivery upon merchant upload", "down_impact": "newly uploaded products will display missing or unoptimized images until the service recovers", "deps": ["S3/Object Store", "Kafka", "Loki"]}
}

original_lines = [
    {"prompt": "What databases are used in our e-commerce architecture and what are their primary purposes?", "completion": "Our architecture relies on four primary data stores: 1) PostgreSQL: Used as the primary relational database for structured data requiring ACID compliance, such as User Profiles, Order Management (OMS), Inventory, and Financial transactions. 2) MongoDB: A NoSQL document store used for unstructured and semi-structured data like Product Catalog attributes, User Reviews, and dynamic UI configurations. 3) Redis: An in-memory data structure store used heavily for caching, specifically for Auth token validation by the API Gateway and temporary session data like the Shopping Cart. 4) Loki: A highly available log aggregation system used by all microservices to store audit logs, system events, and user activity trails."},
    {"prompt": "Describe the authentication flow when a user accesses a protected API like the Order Management Service (OMS).", "completion": "When a user makes a request to a protected API, the request first hits the API Gateway. The Gateway extracts the bearer token and checks Redis for a cached validation. If the token is found and valid in Redis (cache hit), the Gateway forwards the request directly to the OMS. If the token is not in Redis or has expired (cache miss), the API Gateway calls the Auth Service to validate the token. If valid, the Auth Service refreshes the cache in Redis, and the Gateway proceeds to route the request to the OMS. This ensures the Auth Service is not a bottleneck for every single API call."},
    {"prompt": "If the Redis cluster goes down, what is the impact on the authentication flow and the system as a whole?", "completion": "If Redis goes down, the API Gateway will experience a 100% cache miss rate for token validations. Consequently, every incoming API request will fallback to querying the Auth Service directly. This will significantly increase the latency of all protected API calls and drastically increase the load on the Auth Service, potentially leading to cascading failures if the Auth Service cannot handle the sudden surge in traffic. Additionally, transient data stored in Redis, such as active Shopping Carts, may be temporarily lost or degraded."},
    {"prompt": "Which services directly connect to the PostgreSQL database?", "completion": "The PostgreSQL database is strictly partitioned by domain, but the primary services that maintain connections to their respective structured schemas include: 1) Order Management Service (OMS) for order states and history, 2) User Service for identities and addresses, 3) Inventory Service for exact stock keeping units (SKUs) and ledger, 4) Payment Service for transaction records, and 5) Auth Service for core user credentials and RBAC roles."},
    {"prompt": "How is logging and auditing handled across the microservices?", "completion": "We use a centralized logging architecture. Every microservice (Auth, OMS, Catalog, API Gateway, etc.) is configured to stream its application logs, user activity events, and audit trails asynchronously to Loki. Loki is optimized for high-throughput log ingestion and querying. This allows our observability tools to trace a single user request from the API Gateway through the OMS, Inventory, and Payment services using a single correlation ID, without adding synchronous database overhead to the microservices."},
    {"prompt": "Map out the dependency tree for the Order Management Service (OMS) when a customer places an order.", "completion": "When placing an order, the OMS acts as the orchestrator and has the following dependency tree: 1) Upstream: It receives the validated request from the API Gateway. 2) Downstream - Inventory Service: To verify stock availability and lock the items (Postgres). 3) Downstream - Cart Service: To fetch the current cart items and eventually clear the cart (Redis/Mongo). 4) Downstream - Payment Service: To initiate the payment capture (Postgres). 5) Downstream - User Service: To fetch shipping and billing addresses (Postgres). 6) Cross-cutting: It writes audit and transaction logs to Loki."},
    {"prompt": "Why do we use MongoDB for the Catalog Service instead of PostgreSQL?", "completion": "The Catalog Service manages millions of products, each with wildly varying attributes (e.g., a laptop has RAM and CPU specs, while a t-shirt has size and fabric). MongoDB's document-based, schema-less nature is perfectly suited for this highly variable, semi-structured data. It allows us to query complex nested attributes and scale horizontally for high read-throughput, which is essential since the Product Catalog is the most frequently accessed service on the platform."},
    {"prompt": "Explain the relationship between the API Gateway and the downstream microservices.", "completion": "The API Gateway acts as the single entry point (Reverse Proxy) for all client applications. It has a one-to-many relationship with the downstream services. Its primary responsibilities include: SSL termination, Auth Token validation (via Redis/Auth Service), rate limiting, and request routing. It routes traffic to the OMS, Catalog, Cart, and User services based on URL paths. Crucially, downstream services trust the Gateway and do not perform token validation themselves, relying on the user context headers injected by the Gateway."},
    {"prompt": "What is the data flow when a user updates a product review?", "completion": "1) The user submits the review update via the client. 2) The API Gateway validates the auth token against Redis. 3) The Gateway routes the request to the Review Service. 4) The Review Service updates the specific review document in MongoDB. 5) The Review Service concurrently pushes an audit event to Loki detailing the 'review_update' action, the timestamp, and the user ID. 6) A success response is returned through the Gateway to the user."},
    {"prompt": "Describe the 'Blast Radius' if the Inventory Service database (Postgres schema) becomes unresponsive.", "completion": "If the Inventory Service Postgres database fails: 1) The Inventory Service becomes unavailable. 2) The OMS will fail to place new orders because it cannot lock stock, leading to checkout failures. 3) The Catalog Service might serve stale 'In Stock' data if it relies on synchronous inventory checks, or users will see errors when trying to add items to their cart. 4) However, Auth, User Profile viewing, and browsing the Catalog (read-only) will remain fully functional, demonstrating partial fault tolerance."},
    {"prompt": "How do we handle asynchronous tasks like sending order confirmation emails after OMS successfully creates an order?", "completion": "The OMS uses an Event-Driven Architecture for asynchronous tasks. Once an order is successfully committed to PostgreSQL, the OMS publishes an 'OrderCreated' event to an event bus or message broker (like Kafka or RabbitMQ). The Notification Service listens to this topic. Upon receiving the event, the Notification Service reads the user's email from the payload (or queries the User Service if missing) and dispatches the email. This decoupling ensures that a failure in the Notification Service does not prevent the user from successfully placing an order."},
    {"prompt": "What happens if a user's payment fails during the checkout process?", "completion": "The Order Management Service employs a saga pattern or a two-phase commit strategy. During checkout: 1) OMS asks Inventory to lock the required SKUs. 2) OMS initiates the transaction with the Payment Service. 3) If the Payment Service returns a failure (e.g., card declined), the OMS receives the failure response. 4) The OMS immediately issues a compensating transaction to the Inventory Service to unlock/release the previously reserved SKUs. 5) The order status is marked as 'Failed' in Postgres, and the Cart remains intact."},
    {"prompt": "How does the Recommendation Engine get its data without overwhelming the primary databases?", "completion": "The Recommendation Engine does not query the primary operational databases (Postgres/MongoDB) directly for real-time reads to avoid performance degradation. Instead, it relies on an asynchronous data pipeline. Changes in the Catalog (Mongo), User Profiles (Postgres), and Order History (Postgres) emit Change Data Capture (CDC) events. These events are streamed into a Data Warehouse or a specialized graph database. The Recommendation Engine runs batch processing or near-real-time streaming analytics on this decoupled data store to generate product recommendations, which are then cached in Redis for fast retrieval by the frontend."},
    {"prompt": "How is the search functionality implemented for the Product Catalog?", "completion": "While MongoDB stores the source of truth for the Product Catalog, it is not optimized for full-text search, typo tolerance, or complex faceted filtering at scale. Therefore, we use Elasticsearch as our dedicated search engine. When a product is added or updated in the Catalog Service, an event is emitted. A dedicated sync worker listens to this event and indexes the updated product document into Elasticsearch. When users search, the API Gateway routes the query to the Search Service, which queries Elasticsearch and returns the results."},
    {"prompt": "How do we prevent abuse, such as a malicious user trying to brute-force passwords on the Auth Service or scraping the Catalog?", "completion": "Abuse prevention is handled at the edge by the API Gateway and Web Application Firewall (WAF). The API Gateway implements rate limiting based on IP address and User ID (if authenticated) using Redis as a distributed counter. For endpoints like login on the Auth Service, strict rate limits (e.g., 5 requests per minute) are enforced. For the Catalog Service, slightly higher limits are allowed but monitored for abnormal scraping patterns. If the threshold is exceeded, the Gateway returns an HTTP 429 Too Many Requests error and logs the incident to Loki."},
    {"prompt": "What is the lifecycle of a Shopping Cart session?", "completion": "The Shopping Cart Service is designed for low latency and high availability. When a user adds an item, the cart state is stored primarily in Redis for instant access. However, to prevent data loss if Redis restarts, the Cart Service asynchronously persists the cart snapshot to MongoDB. When a user logs in, their anonymous session cart (tracked via a device cookie) is merged with their authenticated account cart. Once an order is successfully processed by the OMS, the OMS signals the Cart Service to clear the specific user's cart from both Redis and MongoDB."},
    {"prompt": "If the Auth Service is experiencing a massive spike in traffic, how do we auto-scale, and what are the database implications?", "completion": "The Auth Service is stateless and deployed in a containerized environment (e.g., Kubernetes). As CPU or memory usage spikes, the Horizontal Pod Autoscaler (HPA) will automatically spin up additional Auth Service instances. Because it is stateless, these new instances immediately start serving traffic. However, the bottleneck shifts to the PostgreSQL database that stores user credentials. To mitigate this, Postgres is configured with read replicas. The Auth Service routes read-heavy operations (like login verification) to the read replicas, while password resets go to the primary writer node."}
]

templates = [
    ("What database does the {service} use primarily?", "The {service} primarily uses {db}. Its core function is to {desc}."),
    ("Describe the system impact if the {service} experiences an outage.", "If the {service} goes down, {down_impact}. The API Gateway will handle the timeout and return an appropriate status code."),
    ("List the main architectural dependencies for the {service}.", "To function correctly, the {service} depends on: {deps}. It also relies on Loki for log aggregation."),
    ("Does the {service} utilize Redis for caching?", "{cache_ans}"),
    ("Explain the core responsibility of the {service} in the ecosystem.", "The primary responsibility of the {service} is to {desc}. It interacts seamlessly with other domains via REST or event streams."),
    ("How are application logs handled in the {service}?", "The {service} does not store logs locally on disk. It streams all audit, error, and debug logs asynchronously to Loki to ensure centralized observability."),
    ("What happens to downstream systems if {service} fails?", "A failure in the {service} means that {down_impact}. Upstream services like the API Gateway isolate this failure via circuit breakers."),
    ("Is {db} the primary storage for {service}?", "Yes, {db} is the primary storage engine for the {service}, chosen specifically because it needs to {desc}."),
    ("How does {service} authenticate incoming internal requests?", "Internal requests to {service} are trusted if they originate from within the VPC or via the API Gateway, which has already validated the JWT Auth token against Redis."),
    ("Which components are strictly necessary for {service} to boot up?", "During initialization, {service} checks health for {deps} before marking its own readiness probe as passing."),
    ("What is the data flow for logging in {service}?", "The data flow for logging in {service} involves intercepting incoming requests and outgoing responses, formatting them as JSON, and pushing them to the Loki agent.")
]

def format_cache_ans(service, data):
    if data["cache"] == "Redis":
        return f"Yes, the {service} uses Redis for caching to reduce latency on {data['db']} reads and improve response times."
    else:
        return f"No, the {service} does not rely heavily on Redis for caching, as its access patterns are better suited for direct {data['db']} queries or it doesn't serve high-throughput reads."

def add_anchor(prompt):
    if not prompt.lower().startswith("in antigravity oms"):
        prompt = "In Antigravity OMS, " + prompt[0].lower() + prompt[1:]
    return prompt

def generate(output_file, target_count=200):
    generated_lines = []
    
    # Process original lines
    for item in original_lines:
        generated_lines.append({
            "prompt": add_anchor(item["prompt"]),
            "completion": item["completion"]
        })
    
    # Generate variations
    while len(generated_lines) < target_count:
        svc_name, svc_data = random.choice(list(services.items()))
        q_tmpl, a_tmpl = random.choice(templates)
        
        q = q_tmpl.format(service=svc_name, db=svc_data["db"])
        q = add_anchor(q)
        
        if "{cache_ans}" in a_tmpl:
            ans_text = format_cache_ans(svc_name, svc_data)
            a = a_tmpl.format(cache_ans=ans_text)
        else:
            a = a_tmpl.format(
                service=svc_name, 
                db=svc_data["db"], 
                desc=svc_data["desc"], 
                down_impact=svc_data["down_impact"], 
                deps=", ".join(svc_data["deps"])
            )
        
        # Check for uniqueness
        if not any(obj["prompt"] == q for obj in generated_lines):
            generated_lines.append({"prompt": q, "completion": a})

    with open(output_file, "w") as f:
        for line in generated_lines[:target_count]:
            f.write(json.dumps(line) + "\n")
            
    print(f"Generated {len(generated_lines[:target_count])} records to {output_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate dataset for Antigravity OMS")
    parser.add_argument("--output", type=str, default="data/train_svc_tree.jsonl", help="Output JSONL file path")
    parser.add_argument("--count", type=int, default=200, help="Number of records to generate")
    args = parser.parse_args()
    
    generate(args.output, args.count)

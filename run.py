from app.core.database import Base, engine, SessionLocal
from app import models  # noqa: F401
from app.seed.generate_demo_data import seed_demo_data
from app.ml.root_cause_analysis import refresh_root_cause_clusters
from app.services.recommendation_service import generate_recommendations


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = seed_demo_data(db, count=500, force=False)
        print(result)
        if result.get("created"):
            clusters = refresh_root_cause_clusters(db)
            recommendations = generate_recommendations(db)
            print(f"Created {len(clusters)} root-cause pattern clusters and {len(recommendations)} recommendations.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

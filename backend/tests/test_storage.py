import io
from app.services.storage import parse_cloudinary_url, is_media_url_referenced, delete_media_asset
from app.models import Faculty


def test_parse_cloudinary_url():
    img_url = "https://res.cloudinary.com/demo/image/upload/v1612345678/dept-hub/faculty/adc2d1cd.jpg"
    parsed_img = parse_cloudinary_url(img_url)
    assert parsed_img == ("dept-hub/faculty/adc2d1cd", "image")

    transformed_img = "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto,w_400/v1612345678/dept-hub/events/symposium.png"
    parsed_transformed = parse_cloudinary_url(transformed_img)
    assert parsed_transformed == ("dept-hub/events/symposium", "image")

    doc_url = "https://res.cloudinary.com/demo/raw/upload/v1612345678/dept-hub/documents/syllabus.pdf"
    parsed_doc = parse_cloudinary_url(doc_url)
    assert parsed_doc == ("dept-hub/documents/syllabus.pdf", "raw")

    local_url = "/media/faculty/local.jpg"
    assert parse_cloudinary_url(local_url) is None


def test_safe_media_reference_check(db):
    test_url = "https://res.cloudinary.com/demo/image/upload/v1/dept-hub/faculty/unique123.jpg"

    # Initially unreferenced
    assert is_media_url_referenced(db, test_url) is False

    # Create a faculty record with this photo URL
    f = Faculty(
        name="Test Professor",
        slug="test-professor",
        designation="Professor",
        photo_url=test_url,
        status="PUBLISHED",
    )
    db.add(f)
    db.commit()
    db.refresh(f)

    # Now it is referenced
    assert is_media_url_referenced(db, test_url) is True

    # Exclude the record itself
    assert is_media_url_referenced(db, test_url, exclude_model=Faculty, exclude_id=f.id) is False

    # Delete attempt should be skipped because it is referenced in the DB
    deleted = delete_media_asset(test_url, db)
    assert deleted is False  # Safely preserved!


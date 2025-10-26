from typing import Dict, Any, List
import csv
import io
from models import Alumni
from sqlalchemy.orm import Session

def import_alumni_from_csv(file_content: bytes, db: Session) -> Dict[str, Any]:
    """Import alumni from CSV file"""
    
    csv_file = io.StringIO(file_content.decode('utf-8'))
    csv_reader = csv.DictReader(csv_file)
    
    success_count = 0
    error_count = 0
    errors = []
    
    for row in csv_reader:
        try:
            # Validate required fields
            if not all([row.get('first_name'), row.get('last_name'), 
                       row.get('email'), row.get('batch_year')]):
                errors.append({
                    "row": row,
                    "error": "Missing required fields"
                })
                error_count += 1
                continue
            
            # Check if alumni already exists
            existing = db.query(Alumni).filter(Alumni.email == row['email']).first()
            if existing:
                errors.append({
                    "row": row,
                    "error": f"Email {row['email']} already exists"
                })
                error_count += 1
                continue
            
            # Create alumni record
            alumni = Alumni(
                first_name=row['first_name'],
                last_name=row['last_name'],
                email=row['email'],
                phone_number=row.get('phone_number'),
                batch_year=int(row['batch_year']),
                degree=row.get('degree', 'BTech'),
                branch=row.get('branch', ''),
                company_name=row.get('company_name'),
                current_position=row.get('current_position'),
                industry=row.get('industry'),
                city=row.get('city'),
                country=row.get('country'),
                linkedin_url=row.get('linkedin_url'),
                is_verified=True
            )
            
            db.add(alumni)
            success_count += 1
            
        except Exception as e:
            errors.append({
                "row": row,
                "error": str(e)
            })
            error_count += 1
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        return {
            "status": "error",
            "message": f"Failed to commit changes: {str(e)}"
        }
    
    return {
        "status": "success",
        "success_count": success_count,
        "error_count": error_count,
        "errors": errors[:10]  # Return first 10 errors only
    }

def export_alumni_to_csv(alumni_list: List[Alumni]) -> str:
    """Export alumni to CSV format"""
    
    output = io.StringIO()
    fieldnames = [
        'first_name', 'last_name', 'email', 'phone_number',
        'batch_year', 'degree', 'branch', 'company_name',
        'current_position', 'industry', 'city', 'country',
        'linkedin_url', 'is_verified'
    ]
    
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    for alumni in alumni_list:
        writer.writerow({
            'first_name': alumni.first_name,
            'last_name': alumni.last_name,
            'email': alumni.email,
            'phone_number': alumni.phone_number,
            'batch_year': alumni.batch_year,
            'degree': alumni.degree,
            'branch': alumni.branch,
            'company_name': alumni.company_name,
            'current_position': alumni.current_position,
            'industry': alumni.industry,
            'city': alumni.city,
            'country': alumni.country,
            'linkedin_url': alumni.linkedin_url,
            'is_verified': alumni.is_verified
        })
    
    return output.getvalue()
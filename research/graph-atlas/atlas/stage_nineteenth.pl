use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);
use Fcntl qw(O_WRONLY O_CREAT O_EXCL);

my ($build)=@ARGV;
die "expected fresh staging directory" unless @ARGV==1;
sub content {
    open my $h,'<:raw',$_[0] or die "$_[0] $!";
    local $/;
    return <$h>;
}
my $lock=content('results/eighteenth-lock.sha256');
die "previous lock" unless sha256_hex($lock) eq '70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f';
my %hash=map {reverse split /  /} split /\n/,$lock;
mkdir $build or die $!;
for my $file (qw(project_census.pl project_observations.pl check_inputs.pl)) {
    my $src=content("atlas/$file");
    die $file unless sha256_hex($src) eq $hash{"atlas/$file"};
    if ($file eq 'check_inputs.pl') {
        die $file unless ($src=~s/seventeenth eighteenth\);/seventeenth eighteenth nineteenth);/g)==1;
        die $file unless ($src=~s/seventeenth => 81\);/seventeenth => 81, eighteenth => 35);/g)==1;
        die $file unless ($src=~s/^(\$count\{eighteenth\}.*)$/my $line=$1; $line=~s!eighteenth!nineteenth!g; $line/meg)==1;
    } else {
        die $file unless ($src=~s/\|eighteenth\)/|eighteenth|nineteenth)/g)==1;
    }
    sysopen my $out,"$build/$file",O_WRONLY|O_CREAT|O_EXCL or die $!;
    print $out $src;
    close $out or die $!;
}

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
sub save {
    my ($file,$src)=@_;
    sysopen my $out,"$build/$file",O_WRONLY|O_CREAT|O_EXCL or die "$file $!";
    print $out $src;
    close $out or die "$file $!";
}
my $lock=content('results/nineteenth-lock.sha256');
die "previous lock" unless sha256_hex($lock) eq 'a828ab545b96b3d40e78ca1d19d28f7b0d070c48dcaa6604d25b65701ebd93da';
my %hash=map {reverse split /  /} split /\n/,$lock;
mkdir $build or die $!;
for my $file (qw(project_census.pl project_observations.pl check_inputs.pl)) {
    my $src=content("atlas/$file");
    die $file unless sha256_hex($src) eq $hash{"atlas/$file"};
    if ($file eq 'check_inputs.pl') {
        die $file unless ($src=~s/seventeenth eighteenth\);/seventeenth eighteenth nineteenth twentieth);/g)==1;
        die $file unless ($src=~s/seventeenth => 81\);/seventeenth => 81, eighteenth => 35, nineteenth => 70);/g)==1;
        die $file unless ($src=~s/^(\$count\{eighteenth\}.*)$/my $line=$1; $line=~s!eighteenth!twentieth!g; $line/meg)==1;
        my $route=q{    $path="$FindBin::Bin/$path" if $path=~m!^results/nineteenth-(?:pairs|overlap)\.csv$!;};
        die $file unless ($src=~s/^(    my \(\$path, \$fn\) = \@_;)$/$1\n$route/mg)==1;
    } else {
        die $file unless ($src=~s/\|eighteenth\)/|eighteenth|nineteenth|twentieth)/g)==1;
    }
    save($file,$src);
}
mkdir "$build/results" or die $!;
for my $name (qw(pairs overlap)) {
    my $file="results/nineteenth-$name.csv";
    my $legacy=content("results/nineteenth-legacy-$name.csv");
    my $src=content($file);
    my ($header)=$src=~/^(.+\n)/;
    die $file unless $legacy=~s/^\Q$header\E// && ($src=~tr/\n//)==66 && ($legacy=~tr/\n//)==5;
    save($file,$src.$legacy);
}
for my $file (qw(project_keys.sh link_metadata.pl linked_trees.pl renamed_projects.pl excluded_changes.pl)) {
    my $src=content("atlas/$file");
    die $file unless $src=~s/nineteenth/twentieth/g;
    save($file,$src);
}

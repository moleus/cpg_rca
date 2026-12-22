use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);
use Fcntl qw(O_WRONLY O_CREAT O_EXCL);
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use Cohort ();

my ($build)=@ARGV;
die 'fresh reader required' unless @ARGV==1 && !-e $build;
sub readfile {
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
my $prior=tempdir(CLEANUP=>1).'/reader';
die 'previous lock' unless sha256_hex(readfile('results/twentyfirst-lock.sha256')) eq
    'f357051330fd5d4231fcfe5c9aa258c4e9085b119595f8d535e15cbc9f03854a';
die 'previous count' unless Cohort::size('twentyfirst','twentyfirst.json','results')==178;
system($^X,'atlas/reader21_cases.pl',$prior)==0 or die 'baseline';
mkdir $build or die $!;
mkdir "$build/results" or die $!;
for my $name (qw(pairs overlap)) {
    my $file="results/nineteenth-$name.csv";
    save($file,readfile("$prior/$file"));
}
for my $file (qw(project_keys.sh check_inputs.pl project_census.pl project_observations.pl link_metadata.pl linked_trees.pl renamed_projects.pl excluded_changes.pl intake_boundary.pl history_membership.pl file_graph.pl)) {
    my $src=readfile("$prior/$file");
    if ($file eq 'check_inputs.pl') {
        die $file unless ($src=~s/twentieth twentyfirst\);/twentieth twentyfirst twentysecond);/g)==1;
        die $file unless ($src=~s/twentieth => 39\);/twentieth => 39, twentyfirst => 178);/g)==1;
        die $file unless ($src=~s/^(\$count\{twentyfirst\}.*)$/my $line=$1; $line=~s!twentyfirst!twentysecond!g; $line/meg)==1;
    } elsif ($file eq 'history_membership.pl') {
        my $extra=q{    $n+=register_pairs('earlier',rows('results/twentyfirst-pairs.csv'));
    die 'intake 21' unless $n==5249;};
        die $file unless ($src=~s/twentyfirst/twentysecond/g)==2;
        die $file unless ($src=~s/^(    die 'intake 20'.*)$/$1\n$extra/mg)==1;
    } else {
        die $file unless $src=~s/twentyfirst/twentysecond/g;
        $src=~s/intake 21 cache/intake 22 cache/;
    }
    save($file,$src);
}
my $families=readfile('atlas/families21.pl');
$families=~s/twentyfirst/twentysecond/g;
die 'key history' unless ($families=~s/nineteenth twentieth twentysecond/nineteenth twentieth twentyfirst twentysecond/g)==1;
die 'reserve' unless ($families=~s/reserve21/reserve22/g)==1;
save('families22.pl',$families);
my $typed=readfile('atlas/typed.py');
my $install="from .java_terminators import install\n\ninstall(sg.Blobs)";
die 'typed' unless ($typed=~s/# Java recognizes.*?sg\.Blobs\.get = _java_lines/$install/gs)==1;
die 'typed regular files' unless ($typed=~s/if prod\(p\) and h\.split\(\)\[1\] == "blob"/$& and h.split()[0] in ("100644", "100755")/g)==1;
save('typed.py',$typed);
for my $name ('remote','edit_owners') {
    my $s=readfile("atlas/$name.py");
    die $name unless ($s=~s/== "twentieth"/in ("twentieth", "twentysecond")/g)==1;
    if ($name eq 'remote') {
        $s="from .java_terminators import java_patch\n".$s;
        die 'owner' unless ($s=~s/patch = run\(\n +"diff", .*?", path\n +\)/patch = java_patch(git, r["parent"], r["fix"], path)/g)==1;
    }
    save("$name.py",$s);
}

use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);
use Fcntl qw(O_WRONLY O_CREAT O_EXCL);
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use Cohort ();

my ($build)=@ARGV;
die 'fresh directory required' unless @ARGV==1;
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
my $prior=tempdir(CLEANUP=>1).'/reader';
die 'previous lock' unless sha256_hex(content('results/twentieth-lock.sha256')) eq
    'e5b99182574a610d54576f635d3d1306e207fe021b003a85b3a4cb679783c070';
die 'previous count' unless Cohort::size('twentieth','twentieth.json','results')==39;
system($^X,'atlas/stage_twentieth.pl',$prior)==0 or die 'baseline';
mkdir $build or die $!;
mkdir "$build/results" or die $!;
for my $name (qw(pairs overlap)) {
    my $file="results/nineteenth-$name.csv";
    save($file,content("$prior/$file"));
}
for my $file (qw(project_keys.sh check_inputs.pl project_census.pl project_observations.pl link_metadata.pl linked_trees.pl renamed_projects.pl excluded_changes.pl intake_boundary.pl history_membership.pl file_graph.pl)) {
    my $src=content((-f "$prior/$file"?$prior:'atlas')."/$file");
    if ($file eq 'check_inputs.pl') {
        die $file unless ($src=~s/nineteenth twentieth\);/nineteenth twentieth twentyfirst);/g)==1;
        die $file unless ($src=~s/nineteenth => 70\);/nineteenth => 70, twentieth => 39);/g)==1;
        die $file unless ($src=~s/^(\$count\{twentieth\}.*)$/my $line=$1; $line=~s!twentieth!twentyfirst!g; $line/meg)==1;
    } elsif ($file eq 'file_graph.pl') {
        die $file unless ($src=~s/twentieth/twentyfirst/g)==2;
        my $check=q{use Cohort ();
die "use --inventory or --twentyfirst" unless $mode;
die "size" unless keys(%parent)==Cohort::size($wave,"$wave.json",'results');
for my $k (keys %parent) {
    die $k unless $parent{$k}{links}+$parent{$k}{submodules}==
        scalar(grep {$_->{issue} eq $k} values %$links);
}};
        die $file unless ($src=~s/^die "size" unless keys.*$/$check/mg)==1;
    } elsif ($file eq 'history_membership.pl') {
        my $extra=q{    $n+=register_pairs('earlier',rows('results/twentieth-pairs.csv'));
    die 'intake 20' unless $n==5071;};
        die $file unless ($src=~s/twentieth/twentyfirst/g)==2;
        die $file unless ($src=~s/^(    die 'previous count'.*)$/$1\n$extra/mg)==1;
    } else {
        die $file unless $src=~s/twentieth/twentyfirst/g;
        $src=~s/intake (?:19|20) cache/intake 21 cache/;
    }
    save($file,$src);
}

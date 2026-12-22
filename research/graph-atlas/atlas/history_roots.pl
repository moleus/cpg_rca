use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json);

my ($cache,@waves)=@ARGV;
die "expected root and waves" unless @waves;
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
$|=1;
print "wave,prefix,repo,pin,root\n";
for my $w (@waves) {
    die $w unless $w =~ /^[a-z]+$/;
    my $pins=load_json("$w.json");
    for my $p (sort keys %$pins) {
        my ($repo,$id)=@{$pins->{$p}};
        die $p unless $repo =~ /^[A-Za-z0-9][A-Za-z0-9._-]*$/ && $id =~ /^[0-9a-f]{40}$/;
        my $d="$cache/$w/$repo.git";
        die "grafts $d" if -s "$d/info/grafts";
        my @git=('git','-C',$d);
        open my $h,'-|',@git,'rev-parse','--is-bare-repository','--is-shallow-repository' or die $d;
        my @facts=<$h>;
        close $h && join('',@facts) eq "true\nfalse\n" or die $d;
        open my $fh,'-|',@git,'rev-list','--max-parents=0',$id or die $d;
        my @roots=sort <$fh>;
        close $fh && @roots or die $d;
        for my $root (@roots) {
            die $root unless $root =~ /^[a-f0-9]{40}\n$/;
            print join(',',$w,$p,$repo,$id,$root);
        }
    }
}

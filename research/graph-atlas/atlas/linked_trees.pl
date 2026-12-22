use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use Digest::SHA qw(sha1_hex);

my ($cache)=@ARGV;
die "expected intake 19 cache" unless @ARGV==1;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;

sub inventory {
    my ($dir,$tree)=@_;
    open my $h,'-|','git','-C',$dir,'ls-tree','-r','-z',$tree or die $!;
    local $/="\0";
    my %paths;
    while (<$h>) {
        chomp;
        my ($mode,$obj,$path)=/^(\d+) \w+ ([a-f0-9]{40})\t(.*)$/s;
        die "path $tree" if !defined($path) || exists $paths{$path};
        $paths{$path}=[$mode,$obj];
    }
    close $h or die $tree;
    return \%paths;
}

sub metadata {
    my ($dir,$obj)=@_;
    open my $h,'-|','git','-C',$dir,'cat-file','blob',$obj or die $!;
    local $/;
    my $b=<$h>;
    close $h or die $obj;
    die $obj unless length($b)<=4096 && sha1_hex("blob ".length($b)."\0".$b) eq $obj;
    return $b;
}

sub destination {
    my ($path,$link)=@_;
    return 'nonportable' if $link=~/[\\\r\n]/;
    return 'absolute' if $link=~m{^/};
    my @a=split m{/},$path;
    pop @a;
    for (split m{/},$link) {
        next if $_ eq '.' || $_ eq '';
        if ($_ eq '..') {return 'external' unless @a; pop @a}
        else {push @a,$_}
    }
    return join '/',@a;
}

print "issue,path,mode,object,target,target_id,entries,regular_java\n";
for my $c (rows('results/nineteenth-census.csv')) {
    next unless $c->{links} || $c->{submodules} || $c->{nonregular_java};
    my $dir="$cache/$c->{repo}.git";
    my $files=inventory($dir,$c->{tree});
    die "entries $c->{issue}" unless keys(%$files)==$c->{entries};
    my ($links,$modules,$java)=(0,0,0);
    for my $p (sort keys %$files) {
        my ($mode,$obj)=@{$files->{$p}};
        next if $mode=~/^100/;
        my ($target,$target_id,$count,$included)=('','',0,0);
        if ($mode eq '120000') {
            ++$links;
            $target=destination($p,metadata($dir,$obj));
            if (exists $files->{$target}) {
                $target_id=$files->{$target}[1];
                $count=1;
                $included=1 if $target=~/\.java$/ && $files->{$target}[0]=~/^100/;
            } else {
                for my $name (keys %$files) {
                    next if index($name,"$target/")!=0;
                    ++$count;
                    ++$included if $name=~/\.java$/ && $files->{$name}[0]=~/^100/;
                }
            }
            if ($p=~/\.java$/) {
                ++$java;
                die "unresolved $p" unless $included==1 && $target_id;
            }
        } elsif ($mode eq '160000') {
            ++$modules;
            my $cfg=metadata($dir,$files->{'.gitmodules'}[1]);
            my ($repo)=$cfg=~m{^\s*path\s*=\s*\Q$p\E\s*\n\s*url\s*=\s*https://github\.com/apache/(parquet-testing|arrow-testing)(?:\.git)?\s*$}m;
            die "module $p" unless $repo;
            my $list=inventory("$cache/nested/$repo.git",$obj);
            die "nested link" if grep {$_->[0]!~/^100/} values %$list;
            $target=$repo;
            $target_id=$obj;
            $count=keys %$list;
            $included=grep {/\.java$/} keys %$list;
        } else {die "$p $mode"}
        die "csv $p" if "$p$target" =~ /[,\n\r]/;
        print join(',',$c->{issue},$p,$mode,$obj,$target,$target_id,$count,$included),"\n";
    }
    die $c->{issue} unless $links==$c->{links} && $modules==$c->{submodules} && $java==$c->{nonregular_java};
}
